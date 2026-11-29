"""``[feedback]``: executor state as LED output and the bank indicator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..palette import PALETTE
from . import limits as lim
from .errors import ConfigError
from .fields import bool_, choice, int_, reject_unknown, string, table


@dataclass(frozen=True, slots=True)
class FeedbackSettings:
    """Globale Einstellungen für das Executor-Feedback an MIDI-LEDs."""

    enabled: bool = False
    interval_ms: int = 250
    off_state: str = "dark"
    fallback_color: str = "white"
    #: How long the active bank is shown on the device's button rows (0 = off).
    bank_indicator_ms: int = 2000
    bank_indicator_color: str = "magenta"


def parse_feedback(raw: Any) -> FeedbackSettings:
    path = "feedback"
    data = table(raw, path)
    reject_unknown(
        data,
        {
            "enabled",
            "interval_ms",
            "off_state",
            "fallback_color",
            "bank_indicator_ms",
            "bank_indicator_color",
        },
        path,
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
    bank_indicator_ms = int_(
        data.get("bank_indicator_ms", 2000), f"{path}.bank_indicator_ms"
    )
    low, high = lim.BANK_INDICATOR_MS_MIN, lim.BANK_INDICATOR_MS_MAX
    if not low <= bank_indicator_ms <= high:
        raise ConfigError(
            f"{path}.bank_indicator_ms", f"muss zwischen {low} und {high} liegen"
        )
    bank_indicator_color = string(
        data.get("bank_indicator_color", "magenta"), f"{path}.bank_indicator_color"
    )
    if bank_indicator_color not in PALETTE:
        raise ConfigError(
            f"{path}.bank_indicator_color",
            f"unbekannte Farbe {bank_indicator_color!r}; erlaubt: {', '.join(PALETTE)}",
        )
    return FeedbackSettings(
        enabled,
        interval_ms,
        off_state,
        fallback_color,
        bank_indicator_ms,
        bank_indicator_color,
    )
