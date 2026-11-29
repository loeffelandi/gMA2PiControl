"""Tool-facing spelling of the assignment model.

Agents see ``{"action": "hardkey", "hardkey": "GO"}`` instead of the model's
``{"kind": "key", "hardkey": "GO"}``.  ``assignment_view`` turns a resolved
assignment into that form and ``assignment_from_arguments`` turns tool arguments
back into the model.  Field names in errors are the tool's argument names.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .access import Assignment, AssignmentError, is_integer
from .resolve import key_action

ACTIONS = (
    "hardkey",
    "command",
    "screen_mode",
    "screen",
    "encoder_press",
    "executor",
    "encoder",
    "modifier",
)

SOURCE_LABELS = {
    "explicit-layer": "Bank-Eintrag",
    "explicit-global": "global",
    "inherited-global": "geerbt (global)",
    "inherited-offset": "geerbt mit Bank-Offset",
    "default": "Default",
}

_SUBJECT = {
    "layer-key": "Bank-Taste",
    "playback": "Playback-Ziel",
    "modifier": "Modifier",
    "key": "Globale Taste",
}
_DATIVE = {
    "layer-key": "der Bank-Taste",
    "playback": "dem Playback-Ziel",
    "modifier": "dem Modifier",
    "key": "der globalen Taste",
}


def describe_conflict(conflict: Mapping[str, Any]) -> str:
    shadowed = " und ".join(_DATIVE[name] for name in conflict["shadowed"])
    return f"{_SUBJECT[conflict['winner']]} hat Vorrang vor {shadowed}."


def conflict_view(conflict: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if conflict is None:
        return None
    return {
        "winner": conflict["winner"],
        "shadowed": list(conflict["shadowed"]),
        "explanation": describe_conflict(conflict),
    }


def assignment_view(assignment: Assignment) -> dict[str, Any]:
    """The tool spelling of a model assignment."""

    kind = assignment.get("kind")
    if kind == "key":
        action = key_action(assignment)
        if action == "screen_mode":
            return {"action": "screen_mode"}
        if action == "screen":
            return {"action": "screen", "screen": assignment["screen"]}
        if action == "encoder_press":
            return {"action": "encoder_press", "encoder_press": assignment["encoderPress"]}
        if action == "command":
            return {"action": "command", "command": assignment["command"]}
        return {"action": "hardkey", "hardkey": assignment.get("hardkey")}
    if kind == "playback":
        view: dict[str, Any] = {
            "action": "executor",
            "page": assignment["page"],
            "executor": assignment["executor"],
            "target": assignment["target"],
        }
        if assignment["target"] == "button":
            view["button"] = assignment.get("button", 1)
        view["accelerated"] = bool(assignment.get("accelerated"))
        view["transport"] = assignment.get("transport")
        return view
    if kind == "encoder":
        if assignment.get("slot") is not None:
            return {
                "action": "encoder",
                "slot": assignment["slot"],
                "screen_encoder": assignment.get("screenEncoder"),
            }
        return {"action": "encoder", "attribute": assignment.get("attribute")}
    if kind == "modifier":
        if assignment.get("local"):
            return {"action": "modifier", "local": True}
        return {"action": "modifier", "hardkey": assignment.get("hardkey")}
    return {"action": "none"}


def _integer(arguments: Mapping[str, Any], name: str) -> int:
    value = arguments.get(name)
    if not is_integer(value):
        raise AssignmentError(name, f"{name} muss eine ganze Zahl sein.")
    return int(value)


def _optional_integer(arguments: Mapping[str, Any], name: str) -> int | None:
    return None if arguments.get(name) is None else _integer(arguments, name)


def assignment_from_arguments(arguments: Mapping[str, Any]) -> Assignment:
    """The model assignment of a tool call; ``AssignmentError`` names the faulty argument."""

    action = arguments.get("action")
    if action not in ACTIONS:
        raise AssignmentError("action", f"action muss eines von {', '.join(ACTIONS)} sein.")
    if action == "hardkey":
        return {"kind": "key", "hardkey": _text(arguments.get("hardkey"))}
    if action == "command":
        return {"kind": "key", "command": _text(arguments.get("command"))}
    if action == "screen_mode":
        return {"kind": "key", "screenMode": True}
    if action == "screen":
        return {"kind": "key", "screen": _integer(arguments, "screen")}
    if action == "encoder_press":
        return {"kind": "key", "encoderPress": _integer(arguments, "encoder_press")}
    if action == "modifier":
        if arguments.get("local") is True:
            return {"kind": "modifier", "local": True}
        return {"kind": "modifier", "hardkey": _text(arguments.get("hardkey"))}
    if action == "encoder":
        encoder: Assignment = {
            "kind": "encoder",
            "attribute": _text(arguments.get("attribute")),
            "slot": _optional_integer(arguments, "slot"),
        }
        if arguments.get("screen_encoder") is not None:
            encoder["screenEncoder"] = _integer(arguments, "screen_encoder")
        return encoder
    return _playback(arguments)


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _playback(arguments: Mapping[str, Any]) -> Assignment:
    page = arguments.get("page")
    if page != "current":
        page = _integer(arguments, "page")
    target = arguments.get("target", "button")
    if target not in ("button", "fader"):
        raise AssignmentError("target", "target muss button oder fader sein.")
    transport = arguments.get("transport")
    if transport not in (None, "midi", "web"):
        raise AssignmentError("transport", "transport muss midi oder web sein.")
    accelerated = arguments.get("accelerated", False)
    if not isinstance(accelerated, bool):
        raise AssignmentError("accelerated", "accelerated muss true oder false sein.")
    assignment: Assignment = {
        "kind": "playback",
        "page": page,
        "executor": _integer(arguments, "executor"),
        "target": target,
        "accelerated": accelerated,
        "transport": transport,
    }
    if target == "button":
        button = _optional_integer(arguments, "button")
        assignment["button"] = 1 if button is None else button
    return assignment


def tool_field(action: str, field: str) -> str:
    """The tool argument behind a model field of a failed validation."""

    if action == "encoder" and field == "screen":
        return "screen_encoder"
    return field
