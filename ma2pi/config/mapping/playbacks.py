from __future__ import annotations

from typing import Any, Mapping

from ..fields import choice


def parse_transport(item: Mapping[str, Any], item_path: str) -> str | None:
    if "transport" not in item:
        return None
    return choice(item["transport"], f"{item_path}.transport", {"midi", "web"})


def effective_transport(kind: str, transport: str | None, midi_enabled: bool) -> str:
    """Transport of a resolved playback target (``midi`` or ``web``)."""

    if transport is not None:
        return transport
    return "midi" if kind == "button" and midi_enabled else "web"
