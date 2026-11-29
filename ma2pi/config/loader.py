"""Entry points: parse a TOML table into ``AppConfig`` and find/load the file.

``parse_config`` only orchestrates; the order of the calls is the order of
validation and decides which ``ConfigError`` a broken file reports first.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any, Mapping

from .bindings import check_bindings
from .app import AppConfig, check_playback_transports, check_power_controls
from .checks import check_graphs, check_led_note_owner, check_midi_address_space
from .connection import parse_ma2, parse_rate_limit, parse_reconnect
from .devices import DeviceConfig, parse_devices
from .errors import ConfigError
from .graphs import parse_graph_settings, parse_graphs
from .fields import int_, reject_unknown, require, table
from .hardkey_codes import parse_hardkeys, require_hardkey_codes
from .layouts import parse_layouts
from .mapping.parse import parse_mapping
from .profiles.files import (
    ProfileFileReader,
    check_profiles_dir,
    fs_reader,
    locate_error,
    merge_profile_files,
)
from .profiles.parse import parse_profiles
from .scenarios.files import (
    ScenarioFileReader,
    ScenarioMerge,
    check_scenarios_dir,
    fs_reader as scenario_fs_reader,
    locate_error as locate_scenario_error,
    merge_scenario_files,
    parse_active,
)
from .scenarios.model import IMPLICIT_SCENARIO, ScenarioSettings
from .services import (
    LedSettings,
    parse_feedback,
    parse_led,
    parse_logging,
    parse_mcp,
    parse_midi_remote,
    parse_power,
    parse_screen_helper,
    parse_web,
)


DEFAULT_CONFIG_PATHS = (
    Path("/var/lib/ma2pi/config.toml"),
    Path("/etc/ma2pi/config.toml"),
    Path("config.toml"),
)


_TOP_LEVEL_KEYS = {
    "schema_version",
    "ma2",
    "reconnect",
    "rate_limit",
    "logging",
    "devices",
    "profiles",
    "mapping",
    "hardkeys",
    "layouts",
    "encoder",
    "web",
    "led",
    "feedback",
    "screen_helper",
    "midi_remote",
    "power",
    "mcp",
    "graph",
    "graphs",
    "profiles_dir",
    "scenarios_dir",
    "scenario",
}


def _check_led_device(led: LedSettings, devices: Mapping[str, DeviceConfig]) -> None:
    """``led.device`` must name a device; several MIDI devices need it explicit."""

    midi_devices = [
        name for name, device in devices.items() if device.backend == "midi"
    ]
    if led.device is not None and led.device not in devices:
        raise ConfigError("led.device", f"unbekanntes Gerät {led.device!r}")
    if len(midi_devices) > 1 and led.device is None and led.enabled:
        raise ConfigError(
            "led.device",
            "bei mehreren MIDI-Geräten muss das LED-Gerät explizit gesetzt sein "
            f"(konfiguriert: {', '.join(sorted(midi_devices))})",
        )


def _check_assembled(config: AppConfig, data: Mapping[str, Any]) -> None:
    """Cross checks on the complete config; the order decides the first error."""

    if "power" in data:
        check_power_controls(config)
    check_led_note_owner(config)
    check_playback_transports(config)
    check_midi_address_space(config)
    check_bindings(config)
    check_graphs(config)


def _load_scenarios(
    data: Mapping[str, Any], read_scenario_files: ScenarioFileReader | None
) -> tuple[Mapping[str, Any], str | None, ScenarioMerge]:
    """Merge scenario files when ``scenarios_dir`` is set; otherwise implicit ``standard``."""

    if "scenarios_dir" not in data:
        active = (
            parse_active(data["scenario"])
            if "scenario" in data
            else IMPLICIT_SCENARIO.id
        )
        if active != IMPLICIT_SCENARIO.id:
            raise ConfigError("scenario.active", "dieses Szenario gibt es nicht")
        return data, None, ScenarioMerge(dict(data), {}, (IMPLICIT_SCENARIO,), active)
    scenarios_dir = check_scenarios_dir(data["scenarios_dir"])
    if read_scenario_files is None:
        raise ConfigError(
            "scenarios_dir", "Szenariodateien können hier nicht gelesen werden"
        )
    merge = merge_scenario_files(
        data, scenarios_dir, read_scenario_files(scenarios_dir)
    )
    return merge.data, scenarios_dir, merge


def parse_config(
    raw: Any,
    source_path: str = "",
    *,
    read_profile_files: ProfileFileReader | None = None,
    read_scenario_files: ScenarioFileReader | None = None,
) -> AppConfig:
    """Validate ``raw``; file readers supply ``profiles_dir`` / ``scenarios_dir``."""

    data = dict(table(raw, "config"))
    data.pop("scenarios", None)  # derived list from GET; never a TOML key
    if data.get("scenarios_dir") is None:
        data.pop("scenarios_dir", None)
    reject_unknown(data, _TOP_LEVEL_KEYS, "config")
    version = int_(require(data, "schema_version", "config"), "schema_version")
    if version != 1:
        raise ConfigError("schema_version", "wird nur Version 1 unterstützt")

    profiles_dir = None
    sources: dict[str, str] = {}
    scenarios = ScenarioMerge({}, {}, (IMPLICIT_SCENARIO,), IMPLICIT_SCENARIO.id)
    if "profiles_dir" in data:
        profiles_dir = check_profiles_dir(data["profiles_dir"])
        if read_profile_files is None:
            raise ConfigError(
                "profiles_dir", "Profildateien können hier nicht gelesen werden"
            )
        data, sources = merge_profile_files(
            data, profiles_dir, read_profile_files(profiles_dir)
        )
    try:
        data, scenarios_dir, scenarios = _load_scenarios(data, read_scenario_files)
        return _parse_merged(
            data, version, source_path, profiles_dir, sources, scenarios_dir, scenarios
        )
    except ConfigError as exc:
        located = locate_error(exc, sources)
        located = locate_scenario_error(located, scenarios.sources, scenarios.active)
        if located is exc:
            raise
        raise located from exc


def _parse_merged(
    data: Mapping[str, Any],
    version: int,
    source_path: str,
    profiles_dir: str | None,
    sources: Mapping[str, str],
    scenarios_dir: str | None,
    scenarios: ScenarioMerge,
) -> AppConfig:
    profiles = parse_profiles(require(data, "profiles", "config"))
    devices = parse_devices(require(data, "devices", "config"), profiles)
    ma2 = parse_ma2(require(data, "ma2", "config"))
    mapping = parse_mapping(require(data, "mapping", "config"), profiles, devices)
    layouts = parse_layouts(data.get("layouts"), profiles)
    hardkey_codes = parse_hardkeys(data.get("hardkeys"))
    if ma2.hardkey_transport == "lua":
        require_hardkey_codes(mapping, hardkey_codes)
    reconnect = parse_reconnect(data.get("reconnect", {}))
    rate_limit = parse_rate_limit(data.get("rate_limit", {}))
    logging_settings = parse_logging(data.get("logging", {}))
    web_settings = parse_web(data.get("web", {}))
    led_settings = parse_led(data.get("led", {}))
    feedback_settings = parse_feedback(data.get("feedback", {}))
    _check_led_device(led_settings, devices)

    config = AppConfig(
        schema_version=version,
        ma2=ma2,
        devices=devices,
        profiles=profiles,
        mapping=mapping,
        hardkeys=hardkey_codes,
        layouts=layouts,
        reconnect=reconnect,
        rate_limit=rate_limit,
        logging=logging_settings,
        web=web_settings,
        led=led_settings,
        feedback=feedback_settings,
        screen_helper=parse_screen_helper(data.get("screen_helper", {})),
        midi_remote=parse_midi_remote(data.get("midi_remote", {})),
        power=parse_power(data.get("power", {})),
        mcp=parse_mcp(data.get("mcp", {})),
        graph=parse_graph_settings(data.get("graph", {})),
        graphs=parse_graphs(data.get("graphs", {})),
        source_path=source_path,
        profiles_dir=profiles_dir,
        profile_files=dict(sources),
        scenario=ScenarioSettings(active=scenarios.active),
        scenarios=scenarios.infos,
        scenarios_dir=scenarios_dir,
        scenario_files=dict(scenarios.sources),
    )
    _check_assembled(config, data)
    return config


def load_config(path: str | Path) -> AppConfig:
    source = Path(path)
    try:
        with source.open("rb") as handle:
            raw = tomllib.load(handle)
    except FileNotFoundError as exc:
        raise ConfigError(str(source), "Datei nicht gefunden") from exc
    except OSError as exc:
        raise ConfigError(str(source), f"Datei nicht lesbar: {exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(str(source), f"ungültiges TOML: {exc}") from exc
    try:
        return parse_config(
            raw,
            source_path=str(source),
            read_profile_files=fs_reader(source.parent),
            read_scenario_files=scenario_fs_reader(source.parent),
        )
    except ConfigError as exc:
        if exc.file:
            raise
        location = f"{source}:{exc.path}" if exc.path else str(source)
        raise ConfigError(location, exc.detail) from exc


def find_config(explicit: str | None = None) -> AppConfig:
    if explicit:
        return load_config(explicit)
    for candidate in DEFAULT_CONFIG_PATHS:
        if candidate.exists():
            return load_config(candidate)
    raise ConfigError("config", "keine Konfigurationsdatei gefunden; --config angeben")
