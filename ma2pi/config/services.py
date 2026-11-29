"""Service sections: ``[logging]``, ``[web]``, ``[led]``, ``[feedback]``, ``[screen_helper]``,
``[midi_remote]`` and ``[power]``."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from ..palette import parse_color
from ..palette import PALETTE
from .errors import ConfigError
from . import limits as lim
from .fields import bool_, choice, int_, reject_unknown, string, table


@dataclass(frozen=True, slots=True)
class LoggingSettings:
    level: str = "INFO"


@dataclass(frozen=True, slots=True)
class WebSettings:
    """Settings for the embedded configuration UI.

    ``bind``/``port`` changes only take effect after a service restart; the
    running server keeps its listener.  ``pin`` protects the API and UI with a
    simple numeric code; it is on by default.
    """

    bind: str = "0.0.0.0"
    port: int = 8080
    pin_enabled: bool = False
    pin: str = ""


@dataclass(frozen=True, slots=True)
class ScreenHelperSettings:
    """UDP-Helper auf dem onPC-PC, der Screen-Shortcuts als Keystrokes sendet."""

    enabled: bool = False
    host: str = "192.168.0.10"
    port: int = 5010


@dataclass(frozen=True, slots=True)
class MidiRemoteSettings:
    """Executor buttons as MIDI notes over RTP-MIDI to MA MIDI remotes."""

    enabled: bool = False
    #: ``None`` uses the host of the MA connection.
    host: str | None = None
    port: int = 5004
    channels: tuple[int, ...] = (16,)
    sync: str = "auto"
    telnet_port: int = 30000


@dataclass(frozen=True, slots=True)
class FeedbackSettings:
    """Globale Einstellungen für das Executor-Feedback an MIDI-LEDs."""

    enabled: bool = False
    interval_ms: int = 250
    off_state: str = "dark"
    fallback_color: str = "white"


@dataclass(frozen=True, slots=True)
class PowerSettings:
    """Shutting the Raspberry Pi down from the UI or a key chord.

    ``enabled`` is the master switch for the web button and API.  ``combo``
    watches a chord of held controls (default: MA + Off); while all of them
    stay held, ``confirm_control`` has to be pressed ``confirm_presses`` times
    (default: Please twice).  There are no time limits.
    """

    enabled: bool = True
    combo: bool = True
    hold_controls: tuple[str, ...] = ("ma", "off")
    confirm_control: str = "please_big"
    confirm_presses: int = 2
    console_notice: bool = True


@dataclass(frozen=True, slots=True)
class LedSettings:
    enabled: bool = False
    device: str | None = None
    note: int = 9
    attribute_color: int = 48  # red
    screen_color: int = 8  # green
    brightness: int = 127
    brightness_channel: int = 1
    color_channel: int = 2
    nipple_note: int = 11
    nipple_idle_color: int = 121
    nipple_idle_brightness: int = 25
    nipple_pressed_color: int = 116
    nipple_pressed_brightness: int = 127
    fine_note: int = 10
    fine_color: int = 123
    fine_idle_brightness: int = 25
    fine_pressed_brightness: int = 127
    #: ``auto`` | control name | ``none``; see ``config.bindings``.
    fine_control: str = "auto"
    nipple_control: str = "auto"


def parse_logging(raw: Any) -> LoggingSettings:
    path = "logging"
    data = table(raw, path)
    reject_unknown(data, {"level"}, path)
    level = string(data.get("level", "INFO"), f"{path}.level").upper()
    if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ConfigError(f"{path}.level", "muss ein gültiges Log-Level sein")
    return LoggingSettings(level)


_LED_KEYS = {
    "enabled",
    "device",
    "note",
    "attribute_color",
    "screen_color",
    "brightness",
    "brightness_channel",
    "color_channel",
    "nipple_note",
    "nipple_idle_color",
    "nipple_idle_brightness",
    "nipple_pressed_color",
    "nipple_pressed_brightness",
    "fine_note",
    "fine_color",
    "fine_idle_brightness",
    "fine_pressed_brightness",
    "fine_control",
    "nipple_control",
}


def _led_int(data: Mapping[str, Any], path: str, key: str, default: int, low: int, high: int) -> int:
    value = int_(data.get(key, default), f"{path}.{key}")
    if not low <= value <= high:
        raise ConfigError(f"{path}.{key}", f"muss zwischen {low} und {high} liegen")
    return value


def _led_color(data: Mapping[str, Any], path: str, key: str, default: object) -> int:
    try:
        return parse_color(data.get(key, default))
    except ValueError as exc:
        raise ConfigError(f"{path}.{key}", str(exc)) from exc


def _parse_led_function(data: Mapping[str, Any], path: str) -> dict[str, Any]:
    enabled = bool_(data.get("enabled", False), f"{path}.enabled")
    device = data.get("device")
    if device is not None:
        device = string(device, f"{path}.device")
    note = _led_int(data, path, "note", 9, lim.LED_NOTE_MIN, lim.LED_NOTE_MAX)
    attribute_color = _led_color(data, path, "attribute_color", "red")
    screen_color = _led_color(data, path, "screen_color", "green")
    brightness = _led_int(data, path, "brightness", 127, lim.LED_LEVEL_MIN, lim.LED_LEVEL_MAX)
    return {
        "enabled": enabled,
        "device": device,
        "note": note,
        "attribute_color": attribute_color,
        "screen_color": screen_color,
        "brightness": brightness,
    }


def _parse_led_channels(data: Mapping[str, Any], path: str) -> dict[str, Any]:
    brightness_channel = _led_int(data, path, "brightness_channel", 1, lim.MIDI_CHANNEL_MIN, lim.MIDI_CHANNEL_MAX)
    color_channel = _led_int(data, path, "color_channel", 2, lim.MIDI_CHANNEL_MIN, lim.MIDI_CHANNEL_MAX)
    if brightness_channel == color_channel:
        raise ConfigError(path, "brightness_channel und color_channel müssen verschieden sein")
    return {"brightness_channel": brightness_channel, "color_channel": color_channel}


def _parse_led_nipple(data: Mapping[str, Any], path: str) -> dict[str, Any]:
    nipple_note = _led_int(data, path, "nipple_note", 11, lim.LED_NOTE_MIN, lim.LED_NOTE_MAX)
    idle_color = _led_color(data, path, "nipple_idle_color", 121)
    pressed_color = _led_color(data, path, "nipple_pressed_color", 116)
    idle_brightness = _led_int(data, path, "nipple_idle_brightness", 25, lim.LED_LEVEL_MIN, lim.LED_LEVEL_MAX)
    pressed_brightness = _led_int(data, path, "nipple_pressed_brightness", 127, lim.LED_LEVEL_MIN, lim.LED_LEVEL_MAX)
    return {
        "nipple_note": nipple_note,
        "nipple_idle_color": idle_color,
        "nipple_idle_brightness": idle_brightness,
        "nipple_pressed_color": pressed_color,
        "nipple_pressed_brightness": pressed_brightness,
    }


def _parse_led_fine(data: Mapping[str, Any], path: str) -> dict[str, Any]:
    fine_note = _led_int(data, path, "fine_note", 10, lim.LED_NOTE_MIN, lim.LED_NOTE_MAX)
    fine_color = _led_color(data, path, "fine_color", 123)
    idle = _led_int(data, path, "fine_idle_brightness", 25, lim.LED_LEVEL_MIN, lim.LED_LEVEL_MAX)
    pressed = _led_int(data, path, "fine_pressed_brightness", 127, lim.LED_LEVEL_MIN, lim.LED_LEVEL_MAX)
    return {
        "fine_note": fine_note,
        "fine_color": fine_color,
        "fine_idle_brightness": idle,
        "fine_pressed_brightness": pressed,
    }


def parse_led(raw: Any) -> LedSettings:
    path = "led"
    data = table(raw, path)
    reject_unknown(data, _LED_KEYS, path)
    values = _parse_led_function(data, path)
    values |= _parse_led_channels(data, path)
    values |= _parse_led_nipple(data, path)
    values |= _parse_led_fine(data, path)
    for key in ("fine_control", "nipple_control"):
        values[key] = string(data.get(key, "auto"), f"{path}.{key}")
    return LedSettings(**values)


def parse_feedback(raw: Any) -> FeedbackSettings:
    path = "feedback"
    data = table(raw, path)
    reject_unknown(
        data, {"enabled", "interval_ms", "off_state", "fallback_color"}, path
    )
    enabled = bool_(data.get("enabled", False), f"{path}.enabled")
    interval_ms = int_(data.get("interval_ms", 250), f"{path}.interval_ms")
    low, high = lim.FEEDBACK_INTERVAL_MS_MIN, lim.FEEDBACK_INTERVAL_MS_MAX
    if not low <= interval_ms <= high:
        raise ConfigError(f"{path}.interval_ms", f"muss zwischen {low} und {high} liegen")
    off_state = choice(
        data.get("off_state", "dark"), f"{path}.off_state", {"off", "dark"}
    )
    fallback_color = string(
        data.get("fallback_color", "white"), f"{path}.fallback_color"
    )
    if fallback_color not in PALETTE:
        raise ConfigError(
            f"{path}.fallback_color",
            f"unbekannte Farbe {fallback_color!r}; erlaubt: {', '.join(PALETTE)}",
        )
    return FeedbackSettings(enabled, interval_ms, off_state, fallback_color)


def parse_web(raw: Any) -> WebSettings:
    path = "web"
    data = table(raw, path)
    reject_unknown(data, {"bind", "port", "pin_enabled", "pin"}, path)
    bind = string(data.get("bind", "0.0.0.0"), f"{path}.bind")
    port = int_(data.get("port", 8080), f"{path}.port")
    if not lim.PORT_MIN <= port <= lim.PORT_MAX:
        raise ConfigError(f"{path}.port", f"muss zwischen {lim.PORT_MIN} und {lim.PORT_MAX} liegen")
    pin_enabled = bool_(data.get("pin_enabled", False), f"{path}.pin_enabled")
    pin = string(data.get("pin", ""), f"{path}.pin", allow_empty=True)
    if pin and (not pin.isdigit() or not lim.PIN_LENGTH_MIN <= len(pin) <= lim.PIN_LENGTH_MAX):
        raise ConfigError(
            f"{path}.pin", f"muss aus {lim.PIN_LENGTH_MIN} bis {lim.PIN_LENGTH_MAX} Ziffern bestehen"
        )
    if pin_enabled and not pin:
        raise ConfigError(
            f"{path}.pin", "muss gesetzt sein, wenn pin_enabled true ist"
        )
    return WebSettings(bind=bind, port=port, pin_enabled=pin_enabled, pin=pin)


def parse_screen_helper(raw: Any) -> ScreenHelperSettings:
    path = "screen_helper"
    data = table(raw, path)
    reject_unknown(data, {"enabled", "host", "port"}, path)
    enabled = bool_(data.get("enabled", False), f"{path}.enabled")
    host = string(data.get("host", "192.168.0.10"), f"{path}.host")
    port = int_(data.get("port", 5010), f"{path}.port")
    if not lim.PORT_MIN <= port <= lim.PORT_MAX:
        raise ConfigError(f"{path}.port", f"muss zwischen {lim.PORT_MIN} und {lim.PORT_MAX} liegen")
    return ScreenHelperSettings(enabled=enabled, host=host, port=port)


def parse_power(raw: Any) -> PowerSettings:
    path = "power"
    data = table(raw, path)
    reject_unknown(
        data,
        {
            "enabled",
            "combo",
            "hold_controls",
            "confirm_control",
            "confirm_presses",
            "console_notice",
        },
        path,
    )
    defaults = PowerSettings()
    enabled = bool_(data.get("enabled", defaults.enabled), f"{path}.enabled")
    combo = bool_(data.get("combo", defaults.combo), f"{path}.combo")
    raw_hold = data.get("hold_controls", list(defaults.hold_controls))
    if not isinstance(raw_hold, list):
        raise ConfigError(f"{path}.hold_controls", "muss eine Liste sein")
    hold = tuple(
        string(item, f"{path}.hold_controls[{index}]")
        for index, item in enumerate(raw_hold)
    )
    if not 2 <= len(hold) <= 4:
        raise ConfigError(
            f"{path}.hold_controls", "braucht 2 bis 4 Controls (nie eine einzelne Taste)"
        )
    if len(set(hold)) != len(hold):
        raise ConfigError(f"{path}.hold_controls", "enthält ein Control mehrfach")
    confirm = string(
        data.get("confirm_control", defaults.confirm_control), f"{path}.confirm_control"
    )
    if confirm in hold:
        raise ConfigError(
            f"{path}.confirm_control", "darf nicht zu hold_controls gehören"
        )
    presses = int_(
        data.get("confirm_presses", defaults.confirm_presses), f"{path}.confirm_presses"
    )
    low, high = lim.POWER_CONFIRM_PRESSES_MIN, lim.POWER_CONFIRM_PRESSES_MAX
    if not low <= presses <= high:
        raise ConfigError(f"{path}.confirm_presses", f"muss zwischen {low} und {high} liegen")
    notice = bool_(
        data.get("console_notice", defaults.console_notice), f"{path}.console_notice"
    )
    return PowerSettings(
        enabled=enabled,
        combo=combo,
        hold_controls=hold,
        confirm_control=confirm,
        confirm_presses=presses,
        console_notice=notice,
    )


def parse_midi_remote(raw: Any) -> MidiRemoteSettings:
    path = "midi_remote"
    data = table(raw, path)
    reject_unknown(
        data, {"enabled", "host", "port", "channels", "sync", "telnet_port"}, path
    )
    enabled = bool_(data.get("enabled", False), f"{path}.enabled")
    host = None
    if "host" in data:
        host = string(data["host"], f"{path}.host")
    port = int_(data.get("port", 5004), f"{path}.port")
    if not 1 <= port <= 65534:
        # The data port is port + 1.
        raise ConfigError(f"{path}.port", "muss zwischen 1 und 65534 liegen")
    raw_channels = data.get("channels", [16])
    if not isinstance(raw_channels, list) or not raw_channels:
        raise ConfigError(f"{path}.channels", "muss eine nicht leere Liste sein")
    channels: list[int] = []
    for value in raw_channels:
        channel = int_(value, f"{path}.channels")
        if not 1 <= channel <= 16:
            raise ConfigError(f"{path}.channels", "Kanäle müssen zwischen 1 und 16 liegen")
        if channel in channels:
            raise ConfigError(f"{path}.channels", f"Kanal {channel} doppelt")
        channels.append(channel)
    sync = choice(data.get("sync", "auto"), f"{path}.sync", {"auto", "check", "off"})
    telnet_port = int_(data.get("telnet_port", 30000), f"{path}.telnet_port")
    if not 1 <= telnet_port <= 65535:
        raise ConfigError(f"{path}.telnet_port", "muss zwischen 1 und 65535 liegen")
    return MidiRemoteSettings(
        enabled=enabled,
        host=host,
        port=port,
        channels=tuple(channels),
        sync=sync,
        telnet_port=telnet_port,
    )
