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
from . import limits as lim
from .errors import ConfigError
from .fields import int_, reject_unknown, require, table
from .graphs import parse_graph_settings, parse_graphs
from .hardkey_codes import parse_hardkeys, require_hardkey_codes
from .layouts import parse_layouts
from .mapping.parse import parse_mapping
from .profiles.files import ProfileFileReader, check_profiles_dir, fs_reader, locate_error, merge_profile_files
from .profiles.parse import parse_profiles
from .osc import parse_osc
from .services import LedSettings, parse_feedback, parse_led, parse_logging, parse_mcp, parse_midi_remote, parse_power, parse_screen_helper, parse_web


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
    "osc",
    "graph",
    "graphs",
    "profiles_dir",
}


def _check_led_device(led: LedSettings, devices: Mapping[str, DeviceConfig]) -> None:
    """``led.device`` must name a device; several MIDI devices need it explicit."""

    midi_devices = [name for name, device in devices.items() if device.backend == "midi"]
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


def parse_config(
    raw: Any,
    source_path: str = "",
    *,
    read_profile_files: ProfileFileReader | None = None,
) -> AppConfig:
    """Validate ``raw``; ``read_profile_files`` supplies the files of ``profiles_dir``."""

    data = table(raw, "config")
    reject_unknown(data, _TOP_LEVEL_KEYS, "config")
    version = int_(require(data, "schema_version", "config"), "schema_version")
    if version not in lim.SCHEMA_VERSIONS:
        raise ConfigError(
            "schema_version",
            "wird nur Version 1 oder 2 unterstützt",
        )

    profiles_dir = None
    sources: dict[str, str] = {}
    if "profiles_dir" in data:
        profiles_dir = check_profiles_dir(data["profiles_dir"])
        if read_profile_files is None:
            raise ConfigError("profiles_dir", "Profildateien können hier nicht gelesen werden")
        data, sources = merge_profile_files(data, profiles_dir, read_profile_files(profiles_dir))
    try:
        return _parse_merged(data, version, source_path, profiles_dir, sources)
    except ConfigError as exc:
        located = locate_error(exc, sources)
        if located is exc:
            raise
        raise located from exc


def _parse_merged(
    data: Mapping[str, Any],
    version: int,
    source_path: str,
    profiles_dir: str | None,
    sources: Mapping[str, str],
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
        osc=parse_osc(data.get("osc", {})),
        graph=parse_graph_settings(data.get("graph", {})),
        graphs=parse_graphs(data.get("graphs", {})),
        source_path=source_path,
        profiles_dir=profiles_dir,
        profile_files=dict(sources),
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
    from .legacy import migrate_legacy_graph_file, needs_legacy_graph_migration

    if needs_legacy_graph_migration(raw):
        try:
            migrate_legacy_graph_file(source)
        except OSError as exc:
            raise ConfigError(str(source), f"Schemamigration fehlgeschlagen: {exc}") from exc
        try:
            with source.open("rb") as handle:
                raw = tomllib.load(handle)
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise ConfigError(str(source), f"nach der Migration nicht lesbar: {exc}") from exc
    try:
        return parse_config(
            raw, source_path=str(source), read_profile_files=fs_reader(source.parent)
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
