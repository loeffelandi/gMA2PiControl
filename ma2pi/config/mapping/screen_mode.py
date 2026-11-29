"""``[mapping.screen_mode]``: the momentary screen-encoder modifier."""

from __future__ import annotations

from typing import Any

from ..fields import reject_unknown, string, table
from .model import ScreenModeSettings


def parse_screen_mode(raw: Any) -> ScreenModeSettings:
    if raw is None:
        return ScreenModeSettings()
    path = "mapping.screen_mode"
    data = table(raw, path)
    reject_unknown(data, {"momentary"}, path)
    return ScreenModeSettings(momentary=string(data.get("momentary", "auto"), f"{path}.momentary"))
