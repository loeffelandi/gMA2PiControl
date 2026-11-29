from __future__ import annotations

import math
from typing import Any, Mapping

from . import limits as lim
from .errors import ConfigError


def table(value: Any, path: str) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(path, "muss eine Tabelle sein")
    return value


def reject_unknown(value: Mapping[str, Any], allowed: set[str], path: str) -> None:
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise ConfigError(
            path,
            f"unbekannte Schlüssel: {', '.join(unknown)} (erlaubt: {', '.join(sorted(allowed))})",
        )


def require(value: Mapping[str, Any], key: str, path: str) -> Any:
    if key not in value:
        raise ConfigError(f"{path}.{key}" if path else key, "fehlt")
    return value[key]


def string(value: Any, path: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ConfigError(path, "muss eine Zeichenkette sein")
    if not allow_empty and not value.strip():
        raise ConfigError(path, "darf nicht leer sein")
    return value


def int_(value: Any, path: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(path, "muss eine ganze Zahl sein")
    return value


def float_(value: Any, path: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(path, "muss eine Zahl sein")
    result = float(value)
    if not math.isfinite(result):
        raise ConfigError(path, "muss eine endliche Zahl sein")
    return result


def bool_(value: Any, path: str) -> bool:
    if not isinstance(value, bool):
        raise ConfigError(path, "muss true oder false sein")
    return value


def choice(value: Any, path: str, choices: set[str]) -> str:
    text = string(value, path)
    if text not in choices:
        raise ConfigError(path, f"muss einer von {', '.join(sorted(choices))} sein")
    return text


def midi_note(value: Any, path: str) -> int:
    try:
        note = int(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(path, f"muss eine MIDI-Notennummer zwischen {lim.MIDI_NOTE_MIN} und {lim.MIDI_NOTE_MAX} sein") from exc
    if not lim.MIDI_NOTE_MIN <= note <= lim.MIDI_NOTE_MAX:
        raise ConfigError(path, f"muss zwischen {lim.MIDI_NOTE_MIN} und {lim.MIDI_NOTE_MAX} liegen")
    return note


def midi_velocity(value: Any, path: str) -> int:
    try:
        velocity = int(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(path, "muss eine MIDI-Velocity zwischen 1 und 127 sein") from exc
    if not 1 <= velocity <= 127:
        raise ConfigError(path, "muss zwischen 1 und 127 liegen")
    return velocity
