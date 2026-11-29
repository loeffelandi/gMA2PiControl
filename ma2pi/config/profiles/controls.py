"""``keys`` and the ``controls`` inventory of one profile."""

from __future__ import annotations

from typing import Any, Mapping

from ..errors import ConfigError
from ..fields import choice, int_, reject_unknown, require, string, table
from .model import (
    CONTROL_KINDS,
    ControlProfile,
    EncoderProfile,
    MidiEncoderProfile,
    MidiValueProfile,
)
from .templates import parse_control_groups


def parse_keys(item: Mapping[str, Any], item_path: str) -> dict[str, str]:
    keys_raw = table(item.get("keys", {}), f"{item_path}.keys")
    keys: dict[str, str] = {}
    for code, control in keys_raw.items():
        control = string(control, f"{item_path}.keys.{code}")
        keys[code] = control
    return keys


def _encoder_id_of(
    control_item: Mapping[str, Any], control_path: str, control_id: str, kind: str
) -> int | None:
    if "encoder_id" in control_item:
        if kind != "relative-encoder":
            raise ConfigError(
                f"{control_path}.encoder_id",
                'nur bei kind = "relative-encoder" erlaubt',
            )
        encoder_id = int_(control_item["encoder_id"], f"{control_path}.encoder_id")
        if encoder_id <= 0:
            raise ConfigError(f"{control_path}.encoder_id", "muss größer 0 sein")
        return encoder_id
    if kind == "relative-encoder" and control_id.startswith("encoder."):
        suffix = control_id[len("encoder.") :]
        if suffix.isdigit() and int(suffix) > 0:
            return int(suffix)
    return None


def _parse_control(
    raw_control: Any, control_path: str, seen_control_ids: set[str]
) -> ControlProfile:
    control_item = table(raw_control, control_path)
    reject_unknown(control_item, {"id", "kind", "label", "encoder_id"}, control_path)
    control_id = string(require(control_item, "id", control_path), f"{control_path}.id")
    if control_id in seen_control_ids:
        raise ConfigError(
            f"{control_path}.id", f"Control {control_id!r} doppelt im Profil"
        )
    seen_control_ids.add(control_id)
    kind = choice(
        control_item.get("kind", "button"),
        f"{control_path}.kind",
        CONTROL_KINDS,
    )
    label = control_item.get("label")
    if label is not None:
        label = string(label, f"{control_path}.label", allow_empty=True)
    encoder_id = _encoder_id_of(control_item, control_path, control_id, kind)
    return ControlProfile(control_id, kind, label, encoder_id)


def parse_controls(item: Mapping[str, Any], item_path: str) -> list[ControlProfile]:
    if "control_groups" in item:
        if "controls" in item:
            raise ConfigError(
                item_path,
                "controls und control_groups schließen sich aus; ein Inventar "
                "entweder ausschreiben oder als Gruppen angeben",
            )
        return parse_control_groups(item, item_path)
    controls_raw = item.get("controls", [])
    if not isinstance(controls_raw, list):
        raise ConfigError(f"{item_path}.controls", "muss ein Array of Tables sein")
    seen_control_ids: set[str] = set()
    return [
        _parse_control(raw_control, f"{item_path}.controls[{index}]", seen_control_ids)
        for index, raw_control in enumerate(controls_raw)
    ]


def derive_controls(
    keys: Mapping[str, str],
    notes: Mapping[int, str],
    midi_values: list[MidiValueProfile],
    midi_encoders: list[MidiEncoderProfile],
    encoders: list[EncoderProfile],
) -> list[ControlProfile]:
    """Control inventory of a profile that declares none: inferred from bindings."""

    derived: dict[str, str] = {}
    for control in keys.values():
        derived.setdefault(control, "button")
    for control in notes.values():
        derived.setdefault(control, "button")
    for value in midi_values:
        derived.setdefault(value.control, value.kind)
    for encoder in midi_encoders:
        derived.setdefault(f"encoder.{encoder.id}", "relative-encoder")
    for encoder in encoders:
        derived.setdefault(f"encoder.{encoder.id}", "relative-encoder")
    return [ControlProfile(control_id, kind) for control_id, kind in derived.items()]
