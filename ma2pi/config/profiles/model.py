from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping


#: Kinds a profile control may have (written out or from a control group).
CONTROL_KINDS = {"button", "fader", "poti", "encoder", "relative-encoder"}


@dataclass(frozen=True, slots=True)
class EncoderProfile:
    id: int
    control: str
    detents_per_revolution: int = 24
    direction: int = 1
    threshold: float = 0.0


@dataclass(frozen=True, slots=True)
class MidiEncoderProfile:
    id: int
    note: int
    cw_velocity: int = 127
    ccw_velocity: int = 1
    direction: int = 1


@dataclass(frozen=True, slots=True)
class MidiValueProfile:
    control: str
    note: int
    kind: str = "fader"


@dataclass(frozen=True, slots=True)
class ControlProfile:
    """Physical control declared independently of its learned note."""

    id: str
    kind: str = "button"
    label: str | None = None
    encoder_id: int | None = None


@dataclass(frozen=True, slots=True)
class BankProfile:
    """One device bank: its MIDI channel and note-to-control bindings."""

    number: int
    channel: int
    notes: Mapping[int, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class LedFeedbackProfile:
    """How a profile's controls report executor state as LED frames.

    ``notes`` restricts feedback to notes that actually have an LED; ``None``
    means every button note of the profile is LED-capable.  ``enabled`` turns
    the output off for this profile only, and ``frame_interval_ms`` is the
    minimum gap between two LED frames sent to one device.
    ``refresh_interval_ms`` re-sends every LED once per interval (``0`` = off);
    a device that ignores LED notes of banks it does not show and does not
    announce a bank switch needs it.  ``bright_level``,
    ``dark_level`` and ``colors`` (palette name, colour index) only apply to
    ``asl-mk2``.
    """

    protocol: str = "midicraft-v2"
    notes: tuple[int, ...] | None = None
    enabled: bool = True
    frame_interval_ms: int = 20
    bright_level: int = 127
    dark_level: int = 25
    colors: tuple[tuple[str, int], ...] = ()
    refresh_interval_ms: int = 0


@dataclass(frozen=True, slots=True)
class ProfileConfig:
    keys: Mapping[str, str] = field(default_factory=dict)
    encoders: tuple[EncoderProfile, ...] = ()
    notes: Mapping[int, str] = field(default_factory=dict)
    midi_encoders: tuple[MidiEncoderProfile, ...] = ()
    midi_values: tuple[MidiValueProfile, ...] = ()
    controls: tuple[ControlProfile, ...] = ()
    banks: tuple[BankProfile, ...] = ()
    led_feedback: LedFeedbackProfile | None = None

    @property
    def control_kinds(self) -> dict[str, str]:
        """Logical control name to semantic kind, independent of bindings."""

        kinds: dict[str, str] = {}
        for control in self.controls:
            kinds[control.id] = control.kind
        for control in self.keys.values():
            kinds.setdefault(control, "button")
        for control in self.notes.values():
            kinds.setdefault(control, "button")
        for value in self.midi_values:
            kinds.setdefault(value.control, value.kind)
        for enc in self.midi_encoders:
            kinds.setdefault(f"encoder.{enc.id}", "relative-encoder")
        for enc in self.encoders:
            kinds.setdefault(f"encoder.{enc.id}", "relative-encoder")
        return kinds

    @property
    def relative_encoder_ids(self) -> dict[str, int]:
        """Map control name -> integer encoder id for relative encoders."""

        result: dict[str, int] = {}
        for enc in self.encoders:
            result[f"encoder.{enc.id}"] = enc.id
        for enc in self.midi_encoders:
            result[f"encoder.{enc.id}"] = enc.id
        for ctrl in self.controls:
            if ctrl.kind == "relative-encoder" and ctrl.encoder_id is not None:
                result[ctrl.id] = ctrl.encoder_id
        return result

    @property
    def control_names(self) -> set[str]:
        return set(self.control_kinds)

    def bank(self, number: int) -> BankProfile | None:
        return next((bank for bank in self.banks if bank.number == number), None)

    def bank_for_channel(self, channel: int) -> BankProfile | None:
        return next((bank for bank in self.banks if bank.channel == channel), None)
