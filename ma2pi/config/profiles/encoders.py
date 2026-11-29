"""Relative encoders of one profile: ``encoders`` (HID) and ``midi_encoders``."""

from __future__ import annotations

from typing import Any, Mapping

from ..errors import ConfigError
from ..fields import float_, int_, midi_note, midi_velocity, reject_unknown, require, string, table
from .model import ControlProfile, EncoderProfile, MidiEncoderProfile
from .registry import ProfileRegistry


def _direction(item: Mapping[str, Any], path: str) -> int:
    direction = int_(item.get("direction", 1), f"{path}.direction")
    if direction not in (-1, 1):
        raise ConfigError(f"{path}.direction", "muss 1 oder -1 sein")
    return direction


def _parse_encoder(
    raw_encoder: Any,
    enc_path: str,
    registry: ProfileRegistry,
    seen_ids: set[int],
    seen_controls: set[str],
) -> EncoderProfile:
    enc = table(raw_encoder, enc_path)
    reject_unknown(
        enc,
        {"id", "control", "detents_per_revolution", "direction", "threshold"},
        enc_path,
    )
    enc_id = int_(require(enc, "id", enc_path), f"{enc_path}.id")
    if enc_id <= 0:
        raise ConfigError(f"{enc_path}.id", "muss größer 0 sein")
    if enc_id in seen_ids:
        raise ConfigError(f"{enc_path}.id", f"doppelte Encoder-ID {enc_id}")
    registry.claim_encoder_id(enc_id, f"{enc_path}.id")
    seen_ids.add(enc_id)
    control = string(require(enc, "control", enc_path), f"{enc_path}.control")
    if control in seen_controls:
        raise ConfigError(f"{enc_path}.control", f"Control {control!r} doppelt im Profil")
    seen_controls.add(control)
    detents = int_(
        enc.get("detents_per_revolution", 24),
        f"{enc_path}.detents_per_revolution",
    )
    if detents <= 0:
        raise ConfigError(f"{enc_path}.detents_per_revolution", "muss größer 0 sein")
    direction = _direction(enc, enc_path)
    threshold = float_(enc.get("threshold", 0.0), f"{enc_path}.threshold")
    if threshold < 0:
        raise ConfigError(f"{enc_path}.threshold", "darf nicht negativ sein")
    return EncoderProfile(enc_id, control, detents, direction, threshold)


def parse_encoders(
    item: Mapping[str, Any], item_path: str, registry: ProfileRegistry
) -> list[EncoderProfile]:
    encoders_raw = item.get("encoders", [])
    if not isinstance(encoders_raw, list):
        raise ConfigError(f"{item_path}.encoders", "muss ein Array of Tables sein")
    seen_ids: set[int] = set()
    seen_controls: set[str] = set()
    return [
        _parse_encoder(
            raw_encoder, f"{item_path}.encoders[{index}]", registry, seen_ids, seen_controls
        )
        for index, raw_encoder in enumerate(encoders_raw)
    ]


def _parse_midi_encoder(
    raw_encoder: Any, enc_path: str, registry: ProfileRegistry, used_notes: set[int]
) -> MidiEncoderProfile:
    enc = table(raw_encoder, enc_path)
    reject_unknown(
        enc,
        {"id", "note", "cw_velocity", "ccw_velocity", "direction"},
        enc_path,
    )
    enc_id = int_(require(enc, "id", enc_path), f"{enc_path}.id")
    if enc_id <= 0:
        raise ConfigError(f"{enc_path}.id", "muss größer 0 sein")
    registry.claim_encoder_id(enc_id, f"{enc_path}.id")
    note = midi_note(require(enc, "note", enc_path), f"{enc_path}.note")
    if note in used_notes:
        raise ConfigError(
            enc_path,
            f"MIDI-Note {note} wird bereits von einer Taste oder einem Encoder verwendet",
        )
    used_notes.add(note)
    cw_velocity = midi_velocity(enc.get("cw_velocity", 127), f"{enc_path}.cw_velocity")
    ccw_velocity = midi_velocity(enc.get("ccw_velocity", 1), f"{enc_path}.ccw_velocity")
    if cw_velocity == ccw_velocity:
        raise ConfigError(
            enc_path, "cw_velocity und ccw_velocity müssen verschieden sein"
        )
    direction = _direction(enc, enc_path)
    return MidiEncoderProfile(enc_id, note, cw_velocity, ccw_velocity, direction)


def parse_midi_encoders(
    item: Mapping[str, Any],
    item_path: str,
    registry: ProfileRegistry,
    used_notes: set[int],
) -> list[MidiEncoderProfile]:
    """``used_notes`` is updated with every note an encoder takes."""

    raw_list = item.get("midi_encoders", [])
    if not isinstance(raw_list, list):
        raise ConfigError(f"{item_path}.midi_encoders", "muss ein Array of Tables sein")
    return [
        _parse_midi_encoder(
            raw_encoder, f"{item_path}.midi_encoders[{index}]", registry, used_notes
        )
        for index, raw_encoder in enumerate(raw_list)
    ]


def claim_banked_encoder_ids(
    controls: list[ControlProfile], item_path: str, registry: ProfileRegistry
) -> None:
    """Explicit IDs of banked relative encoders; automatic ones come later."""

    for ctrl in controls:
        if ctrl.kind == "relative-encoder" and ctrl.encoder_id is not None:
            registry.claim_encoder_id(ctrl.encoder_id, f"{item_path}.controls")
