"""``[profiles]``: orchestrates the section parsers for each profile."""

from __future__ import annotations

from typing import Any, Mapping

from ..errors import ConfigError
from ..fields import reject_unknown, table
from .controls import derive_controls, parse_controls, parse_keys
from .encoders import claim_banked_encoder_ids, parse_encoders, parse_midi_encoders
from .led_feedback import parse_led_feedback
from .model import ControlProfile, ProfileConfig
from .notes_banks import parse_banks, parse_midi_values, parse_notes
from .registry import ProfileRegistry

_PROFILE_KEYS = {
    "keys",
    "encoders",
    "notes",
    "midi_encoders",
    "midi_values",
    "controls",
    "control_groups",
    "bank_count",
    "banks",
    "led_feedback",
}


def _parse_profile(
    name: str, entry: Any, item_path: str, registry: ProfileRegistry
) -> ProfileConfig:
    item = table(entry, item_path)
    reject_unknown(item, _PROFILE_KEYS, item_path)
    keys = parse_keys(item, item_path)
    controls = parse_controls(item, item_path)
    declared_controls = {control.id for control in controls}
    encoders = parse_encoders(item, item_path, registry)
    notes = parse_notes(item, item_path, declared_controls)
    used_notes = set(notes)
    midi_encoders = parse_midi_encoders(item, item_path, registry, used_notes)
    midi_values = parse_midi_values(item, item_path, declared_controls, used_notes)
    banks = parse_banks(item, item_path, controls, declared_controls)

    if banks and (notes or midi_encoders or midi_values):
        raise ConfigError(
            item_path,
            "Bänke und flache Noten schließen sich aus; Noten je Bank definieren",
        )
    # Explicit IDs of banked relative encoders are claimed first; automatic IDs
    # are assigned once every explicit ID in every profile is registered.
    if banks and controls:
        claim_banked_encoder_ids(controls, item_path, registry)

    led_feedback = parse_led_feedback(item, item_path, notes, banks)

    if not controls:
        controls = derive_controls(keys, notes, midi_values, midi_encoders, encoders)

    profile_controls = {control.id for control in controls}
    profile_controls.update(keys.values())
    profile_controls.update(notes.values())
    profile_controls.update(value.control for value in midi_values)
    registry.claim_controls(name, f"{item_path}.controls", profile_controls)

    return ProfileConfig(
        keys=keys,
        encoders=tuple(encoders),
        notes=notes,
        midi_encoders=tuple(midi_encoders),
        midi_values=tuple(midi_values),
        controls=tuple(controls),
        banks=tuple(banks),
        led_feedback=led_feedback,
    )


def _assign_auto_encoder_ids(
    profiles: dict[str, ProfileConfig], registry: ProfileRegistry
) -> None:
    """Give banked ``relative-encoder`` controls without an ID the next free one."""

    for name, profile in list(profiles.items()):
        if not profile.banks or not profile.controls:
            continue
        if not any(
            ctrl.kind == "relative-encoder" and ctrl.encoder_id is None
            for ctrl in profile.controls
        ):
            continue
        resolved_controls = [
            ControlProfile(
                ctrl.id, ctrl.kind, ctrl.label, registry.next_auto_encoder_id()
            )
            if ctrl.kind == "relative-encoder" and ctrl.encoder_id is None
            else ctrl
            for ctrl in profile.controls
        ]
        profiles[name] = ProfileConfig(
            keys=profile.keys,
            encoders=profile.encoders,
            notes=profile.notes,
            midi_encoders=profile.midi_encoders,
            midi_values=profile.midi_values,
            controls=tuple(resolved_controls),
            banks=profile.banks,
            led_feedback=profile.led_feedback,
        )


def parse_profiles(raw: Any) -> Mapping[str, ProfileConfig]:
    path = "profiles"
    data = table(raw, path)
    if not data:
        raise ConfigError(path, "mindestens ein Profil konfigurieren")
    registry = ProfileRegistry()
    profiles: dict[str, ProfileConfig] = {}
    for name, entry in data.items():
        profiles[name] = _parse_profile(name, entry, f"{path}.{name}", registry)
    _assign_auto_encoder_ids(profiles, registry)
    return profiles
