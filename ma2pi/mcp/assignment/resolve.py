"""Resolver of the assignment model (port of ``resolveAssignment`` in ``assignment.ts``).

It reports the *configured* target: which assignment a control has in a scope,
where it comes from, which bank offset applies and which layers shadow each
other.  Executor topology (wide executors) is a runtime concern and not modelled.
"""

from __future__ import annotations

from typing import Any

from .access import (
    VALUE_KINDS,
    Assignment,
    Config,
    ControlRef,
    Scope,
    bank_offset,
    dig,
    global_encoders,
    layer_encoders,
    layer_of,
    mapping_of,
    number,
    obj,
    screen_encoder_for,
)

Resolved = dict[str, Any]


def key_from_raw(raw: dict[str, Any]) -> Assignment:
    if raw.get("screen_mode"):
        return {"kind": "key", "screenMode": True}
    if raw.get("screen") is not None:
        return {"kind": "key", "screen": number(raw["screen"])}
    if raw.get("encoder_press") is not None:
        return {"kind": "key", "encoderPress": number(raw["encoder_press"])}
    if raw.get("command"):
        return {"kind": "key", "command": str(raw["command"])}
    hardkey = raw.get("hardkey")
    return {"kind": "key", "hardkey": str(hardkey) if hardkey else None}


def key_action(key: Assignment) -> str:
    if key.get("screenMode"):
        return "screen_mode"
    if key.get("screen") is not None:
        return "screen"
    if key.get("encoderPress") is not None:
        return "encoder_press"
    if key.get("command") is not None:
        return "command"
    return "hardkey"


def _transport_of(value: Any) -> str | None:
    return value if value in ("midi", "web") else None


def _resolve_key(config: Config, scope: Scope, ref: ControlRef) -> Resolved | None:
    if scope.is_bank:
        layer_key = obj(dig(layer_of(config, scope.device, scope.bank), "keys", ref.control))
        if layer_key is not None:
            return {"assignment": key_from_raw(layer_key), "source": "explicit-layer"}
    global_key = obj(dig(mapping_of(config), "keys", ref.control))
    if not global_key:
        return None
    return {
        "assignment": key_from_raw(global_key),
        "source": "explicit-global" if not scope.is_bank else "inherited-global",
    }


def _resolve_playback(config: Config, scope: Scope, ref: ControlRef) -> Resolved | None:
    base = obj(dig(mapping_of(config), "playbacks", ref.control))
    override = (
        obj(dig(layer_of(config, scope.device, scope.bank), "playbacks", ref.control))
        if scope.is_bank
        else None
    )
    if base is None and override is None:
        return None

    def pick(name: str) -> Any:
        if override is not None and override.get(name) is not None:
            return override[name]
        return base.get(name) if base is not None else None

    page = pick("page")
    executor = pick("executor")
    if page is None or executor is None:
        return None
    overrides_executor = override is not None and override.get("executor") is not None
    offset = (
        bank_offset(config, scope.device, scope.bank, ref.bank_size)
        if scope.is_bank and not overrides_executor
        else 0
    )
    button = pick("button")
    assignment = {
        "kind": "playback",
        "page": "current" if page == "current" else number(page),
        "executor": number(executor) + offset,
        "target": "fader" if pick("kind") == "fader" else "button",
        "button": 1 if button is None else number(button),
        "accelerated": pick("accelerated") is True,
        "transport": _transport_of(pick("transport")),
    }
    if not scope.is_bank:
        source = "explicit-global"
    elif overrides_executor:
        source = "explicit-layer"
    elif offset != 0:
        source = "inherited-offset"
    else:
        source = "inherited-global"
    return {"assignment": assignment, "source": source, "offset": offset}


def _encoder_assignment(config: Config, entry: dict[str, Any]) -> Assignment:
    slot = entry.get("slot")
    return {
        "kind": "encoder",
        "slot": slot,
        "attribute": entry.get("attribute"),
        "screenEncoder": screen_encoder_for(config, slot) if slot is not None else None,
    }


def _resolve_encoder(config: Config, scope: Scope, ref: ControlRef) -> Resolved | None:
    if ref.encoder_id is None:
        return None
    if scope.is_bank:
        for entry in layer_encoders(config, scope.device, scope.bank):
            if entry["id"] == ref.encoder_id:
                return {"assignment": _encoder_assignment(config, entry), "source": "explicit-layer"}
    for entry in global_encoders(config):
        if entry["id"] == ref.encoder_id:
            return {
                "assignment": _encoder_assignment(config, entry),
                "source": "inherited-global" if scope.is_bank else "explicit-global",
            }
    return None


def _resolve_modifier(config: Config, scope: Scope, ref: ControlRef) -> Resolved | None:
    raw = obj(dig(mapping_of(config), "modifiers", ref.control))
    if raw is None:
        return None
    if raw.get("local"):
        assignment: Assignment = {"kind": "modifier", "local": True}
    else:
        hardkey = raw.get("hardkey")
        assignment = {"kind": "modifier", "hardkey": str(hardkey) if hardkey else None}
    return {
        "assignment": assignment,
        "source": "inherited-global" if scope.is_bank else "explicit-global",
    }


def _conflict(
    ref: ControlRef,
    key: Resolved | None,
    playback: Resolved | None,
    modifier: Resolved | None,
) -> tuple[str | None, dict[str, Any] | None]:
    """Winner among the layers and the conflict report (``None``: no conflict)."""

    if ref.kind is not None and ref.kind in VALUE_KINDS:
        return None, None  # value events: playback target first, then the encoder mapping
    shadowed: list[str] = []
    winner: str | None = None
    if key is not None and key["source"] == "explicit-layer":
        if modifier is not None:
            winner = "modifier"
            shadowed.append("layer-key")
        else:
            winner = "layer-key"
        if playback is not None:
            shadowed.append("playback")
    elif playback is not None:
        winner = "playback"
        if modifier is not None:
            shadowed.append("modifier")
        if key is not None:
            shadowed.append("key")
    elif modifier is not None:
        winner = "modifier"
        if key is not None:
            shadowed.append("key")
    elif key is not None:
        winner = "key"
    conflict = {"winner": winner, "shadowed": shadowed} if winner and shadowed else None
    return winner, conflict


def _pick(layer: Resolved | None) -> Resolved | None:
    if layer is None:
        return None
    return {
        "assignment": layer["assignment"],
        "source": layer["source"],
        "offset": layer.get("offset", 0),
    }


def resolve_assignment(config: Config | None, scope: Scope, ref: ControlRef) -> dict[str, Any]:
    """Resolve every layer of a control and pick the one the daemon acts on.

    Key events: an explicit layer key skips the playback router and goes to the
    engine, where a modifier beats any key; otherwise a playback target beats the
    global key and the modifier.  Value events (faders, encoders) know no layer
    key, so no conflict is reported for them.
    """

    safe = config or {}
    key = _resolve_key(safe, scope, ref)
    playback = _resolve_playback(safe, scope, ref)
    encoder = _resolve_encoder(safe, scope, ref)
    modifier = _resolve_modifier(safe, scope, ref)
    value_control = ref.kind is not None and ref.kind in VALUE_KINDS
    winner, conflict = _conflict(ref, key, playback, modifier)

    picked: Resolved | None = None
    if value_control:
        picked = _pick(playback) or _pick(encoder) or _pick(key) or _pick(modifier)
    elif winner in ("layer-key", "key"):
        picked = _pick(key)
    elif winner == "playback":
        picked = _pick(playback)
    elif winner == "modifier":
        picked = _pick(modifier)
    picked = picked or _pick(encoder)
    return {
        "assignment": picked["assignment"] if picked else {"kind": "none"},
        "source": picked["source"] if picked else "default",
        "offset": picked["offset"] if picked else 0,
        "layers": {"key": key, "playback": playback, "encoder": encoder, "modifier": modifier},
        "conflict": conflict,
    }


def has_entry_in(config: Config | None, scope: Scope, ref: ControlRef) -> bool:
    """True when ``scope`` itself holds an explicit entry for the control."""

    mapping = mapping_of(config)
    if scope.is_bank:
        layer = layer_of(config, scope.device, scope.bank)
        if layer is None:
            return False
        if ref.is_encoder:
            return any(
                entry["id"] == ref.encoder_id
                for entry in layer_encoders(config, scope.device, scope.bank)
            )
        return ref.control in (obj(layer.get("keys")) or {}) or ref.control in (
            obj(layer.get("playbacks")) or {}
        )
    if ref.is_encoder:
        return any(entry["id"] == ref.encoder_id for entry in global_encoders(config))
    return any(
        ref.control in (obj(mapping.get(name)) or {}) for name in ("keys", "playbacks", "modifiers")
    )
