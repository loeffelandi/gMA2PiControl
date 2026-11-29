from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from .app import AppConfig, check_playback_transports, check_power_controls
from .checks import check_led_note_owner, check_midi_address_space
from .connection import parse_ma2, parse_rate_limit, parse_reconnect
from .devices import parse_devices
from .errors import ConfigError
from .fields import int_, reject_unknown, require, table
from .hardkey_codes import parse_hardkeys, require_hardkey_codes
from .layouts import parse_layouts
from .mapping.parse import parse_mapping
from .profiles.parse import parse_profiles
from .services import parse_feedback, parse_led, parse_logging, parse_midi_remote, parse_power, parse_screen_helper, parse_web


DEFAULT_CONFIG_PATHS = (
    Path("/var/lib/ma2pi/config.toml"),
    Path("/etc/ma2pi/config.toml"),
    Path("config.toml"),
)


def parse_config(raw: Any, source_path: str = "") -> AppConfig:
    data = table(raw, "config")
    reject_unknown(
        data,
        {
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
        },
        "config",
    )
    version = int_(require(data, "schema_version", "config"), "schema_version")
    if version != 1:
        raise ConfigError("schema_version", "wird nur Version 1 unterstützt")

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
    midi_devices = [name for name, device in devices.items() if device.backend == "midi"]
    if led_settings.device is not None and led_settings.device not in devices:
        raise ConfigError(
            "led.device",
            f"unbekanntes Gerät {led_settings.device!r}",
        )
    if len(midi_devices) > 1 and led_settings.device is None and led_settings.enabled:
        raise ConfigError(
            "led.device",
            "bei mehreren MIDI-Geräten muss das LED-Gerät explizit gesetzt sein "
            f"(konfiguriert: {', '.join(sorted(midi_devices))})",
        )
    screen_helper_settings = parse_screen_helper(data.get("screen_helper", {}))
    midi_remote_settings = parse_midi_remote(data.get("midi_remote", {}))
    power_settings = parse_power(data.get("power", {}))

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
        screen_helper=screen_helper_settings,
        midi_remote=midi_remote_settings,
        power=power_settings,
        source_path=source_path,
    )
    if "power" in data:
        check_power_controls(config)
    check_led_note_owner(config)
    check_playback_transports(config)
    check_midi_address_space(config)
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
        return parse_config(raw, source_path=str(source))
    except ConfigError as exc:
        location = f"{source}:{exc.path}" if exc.path else str(source)
        raise ConfigError(location, exc.detail) from exc


def find_config(explicit: str | None = None) -> AppConfig:
    if explicit:
        return load_config(explicit)
    for candidate in DEFAULT_CONFIG_PATHS:
        if candidate.exists():
            return load_config(candidate)
    raise ConfigError("config", "keine Konfigurationsdatei gefunden; --config angeben")
