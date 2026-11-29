"""Merge-patch builders of the assignment model (port of ``buildAssignPatch`` and friends).

Unused fields are written as explicit ``None`` (JSON ``null``), so switching the
action never leaves contradictory fields behind.  Encoder lists are replaced as
a whole because merge patches replace arrays.
"""

from __future__ import annotations

from typing import Any

from .access import (
    Assignment,
    AssignmentError,
    Config,
    ControlRef,
    Patch,
    Scope,
    dig,
    global_encoders,
    layer_encoders,
    layer_of,
    mapping_of,
    number,
    obj,
    screen_encoder_for,
    text,
)
from .resolve import key_action
from .validate import validate_assignment


def _area_for(patch: Patch, scope: Scope) -> dict[str, Any]:
    mapping = patch.setdefault("mapping", {})
    if not scope.is_bank:
        return mapping
    banks = mapping.setdefault("device_banks", {}).setdefault(scope.device, {})
    return banks.setdefault(str(scope.bank), {})


def _sorted_by_id(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(entries, key=lambda entry: entry["id"])


def _key_entry(key: Assignment) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "hardkey": None,
        "command": None,
        "screen_mode": None,
        "encoder_press": None,
        "screen": None,
    }
    action = key_action(key)
    if action == "screen_mode":
        entry["screen_mode"] = True
    elif action == "screen":
        entry["screen"] = number(key["screen"])
    elif action == "encoder_press":
        entry["encoder_press"] = number(key["encoderPress"])
    elif action == "command":
        entry["command"] = key["command"]
    else:
        entry["hardkey"] = key["hardkey"]
    return entry


def _playback_entry(
    config: Config, scope: Scope, ref: ControlRef, playback: Assignment
) -> dict[str, Any]:
    fader = playback.get("target") == "fader"
    transport: str | None
    if fader:
        # A bank fader would inherit a global "midi", which faders reject.
        inherited = obj(dig(mapping_of(config), "playbacks", ref.control))
        inherits_midi = (
            scope.is_bank and inherited is not None and inherited.get("transport") == "midi"
        )
        transport = "web" if playback.get("transport") == "web" or inherits_midi else None
    else:
        transport = playback.get("transport")
    page = playback["page"]
    button = playback.get("button")
    return {
        "page": "current" if page == "current" else number(page),
        "executor": number(playback["executor"]),
        "kind": playback["target"],
        "button": None if fader else number(1 if button is None else button),
        "accelerated": bool(playback.get("accelerated")) if ref.kind == "encoder" and fader else None,
        "transport": transport,
    }


def _drop_layer_entries(config: Config, patch: Patch, ref: ControlRef, target: Scope) -> None:
    layer = layer_of(config, target.device, target.bank)
    if layer is None:
        return
    area = _area_for(patch, target)
    if ref.is_encoder:
        entries = layer_encoders(config, target.device, target.bank)
        if any(entry["id"] == ref.encoder_id for entry in entries):
            area["encoders"] = [entry for entry in entries if entry["id"] != ref.encoder_id]
        return
    if ref.control in (obj(layer.get("keys")) or {}):
        area.setdefault("keys", {})[ref.control] = None
    if ref.control in (obj(layer.get("playbacks")) or {}):
        area.setdefault("playbacks", {})[ref.control] = None


def build_assign_patch(
    config: Config | None,
    scope: Scope,
    ref: ControlRef,
    assignment: Assignment,
    replace_override_in: Scope | None = None,
) -> Patch:
    """Merge patch assigning ``assignment`` to ``ref`` in ``scope``.

    ``replace_override_in`` names a bank whose explicit entry for the control is
    replaced as well when the write goes to the global layer, so the edit does
    not stay hidden behind that override.  Raises ``AssignmentError`` for
    invalid values.
    """

    safe = config or {}
    if assignment.get("kind") == "none":
        return build_delete_patch(safe, scope, ref)
    invalid = validate_assignment(assignment)
    if invalid is not None:
        raise invalid

    kind = assignment["kind"]
    if kind == "modifier":
        if assignment.get("local"):
            entry: dict[str, Any] = {"local": True, "hardkey": None}
        else:
            entry = {"hardkey": text(assignment.get("hardkey")), "local": None}
        return {
            "mapping": {
                "modifiers": {ref.control: entry},
                "keys": {ref.control: None},
                "playbacks": {ref.control: None},
            }
        }
    if kind == "encoder":
        return _encoder_patch(safe, scope, ref, assignment, replace_override_in)

    # Key and playback clean up the sibling layer: a key replaces a playback
    # target in the same layer and vice versa.
    patch: Patch = {}
    area = _area_for(patch, scope)
    area["keys"] = {ref.control: None}
    area["playbacks"] = {ref.control: None}
    if not scope.is_bank:
        if ref.control in (obj(mapping_of(safe).get("modifiers")) or {}):
            patch["mapping"].setdefault("modifiers", {})[ref.control] = None
        if replace_override_in is not None:
            _drop_layer_entries(safe, patch, ref, replace_override_in)
    if kind == "key":
        area["keys"][ref.control] = _key_entry(assignment)
    else:
        area["playbacks"][ref.control] = _playback_entry(safe, scope, ref, assignment)
    return patch


def _encoder_patch(
    config: Config,
    scope: Scope,
    ref: ControlRef,
    assignment: Assignment,
    replace_override_in: Scope | None,
) -> Patch:
    encoder_id = ref.encoder_id
    if encoder_id is None:
        raise AssignmentError("control", "Control ist kein Attribut-Encoder.")
    attribute = text(assignment.get("attribute"))
    slot = number(assignment.get("slot"))
    target: dict[str, Any] = (
        {"id": encoder_id, "attribute": attribute} if attribute else {"id": encoder_id, "slot": slot}
    )
    patch: Patch = {}
    if scope.is_bank:
        entries = layer_encoders(config, scope.device, scope.bank)
        _area_for(patch, scope)["encoders"] = _sorted_by_id(
            [entry for entry in entries if entry["id"] != encoder_id] + [target]
        )
        return patch

    current = global_encoders(config)
    previous = next((entry for entry in current if entry["id"] == encoder_id), None)
    previous_slot = previous.get("slot") if previous else None
    following = _sorted_by_id([entry for entry in current if entry["id"] != encoder_id] + [target])
    patch["mapping"] = {"encoders": following}
    if replace_override_in is not None:
        _drop_layer_entries(config, patch, ref, replace_override_in)
    screens: dict[str, int | None] = {}
    if not attribute and slot is not None and 1 <= slot <= 4:
        screen = number(assignment.get("screenEncoder"))
        screen = 0 if screen is None else screen
        if screen >= 5:
            screens[str(slot)] = int(screen)
        elif screen_encoder_for(config, slot) is not None:
            screens[str(slot)] = None
    if (
        previous_slot is not None
        and 1 <= previous_slot <= 4
        and (bool(attribute) or previous_slot != slot)
        and screen_encoder_for(config, previous_slot) is not None
        and not any(entry.get("slot") == previous_slot for entry in following)
    ):
        screens[str(previous_slot)] = None
    if screens:
        patch["mapping"]["screen_encoders"] = screens
    return patch


def build_delete_patch(config: Config | None, scope: Scope, ref: ControlRef) -> Patch:
    """Merge patch removing the explicit entry of ``ref`` in ``scope``."""

    safe = config or {}
    patch: Patch = {}
    area = _area_for(patch, scope)

    if scope.is_bank:
        if ref.is_encoder:
            area["encoders"] = [
                entry
                for entry in layer_encoders(safe, scope.device, scope.bank)
                if entry["id"] != ref.encoder_id
            ]
        else:
            area["keys"] = {ref.control: None}
            area["playbacks"] = {ref.control: None}
        return patch

    if ref.is_encoder:
        current = global_encoders(safe)
        removed = next((entry for entry in current if entry["id"] == ref.encoder_id), None)
        following = [entry for entry in current if entry["id"] != ref.encoder_id]
        area["encoders"] = following
        slot = removed.get("slot") if removed else None
        if (
            slot is not None
            and 1 <= slot <= 4
            and screen_encoder_for(safe, slot) is not None
            and not any(entry.get("slot") == slot for entry in following)
        ):
            area["screen_encoders"] = {str(slot): None}
        return patch

    area["keys"] = {ref.control: None}
    area["playbacks"] = {ref.control: None}
    if ref.control in (obj(mapping_of(safe).get("modifiers")) or {}):
        area["modifiers"] = {ref.control: None}
    return patch
