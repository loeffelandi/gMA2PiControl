"""MIDI notes, ``midi_values`` and ``banks`` of one profile."""

from __future__ import annotations

from typing import Any, Mapping

from ..errors import ConfigError
from ..fields import choice, int_, midi_note, reject_unknown, require, string, table
from .model import BankProfile, ControlProfile, MidiValueProfile


def parse_notes(
    item: Mapping[str, Any], item_path: str, declared_controls: set[str]
) -> dict[int, str]:
    notes_raw = table(item.get("notes", {}), f"{item_path}.notes")
    notes: dict[int, str] = {}
    for note_key, control in notes_raw.items():
        note_path = f"{item_path}.notes.{note_key}"
        note = midi_note(note_key, note_path)
        if note in notes:
            raise ConfigError(note_path, f"MIDI-Note {note} ist doppelt")
        control = string(control, note_path)
        if declared_controls and control not in declared_controls:
            raise ConfigError(
                note_path, f"Control {control!r} fehlt im Control-Inventar"
            )
        notes[note] = control
    return notes


def _parse_midi_value(
    raw_value: Any,
    value_path: str,
    declared_controls: set[str],
    value_controls: set[str],
    used_notes: set[int],
) -> MidiValueProfile:
    value = table(raw_value, value_path)
    reject_unknown(value, {"control", "note", "kind"}, value_path)
    control = string(require(value, "control", value_path), f"{value_path}.control")
    if control in value_controls:
        raise ConfigError(value_path, f"Control {control!r} doppelt im Profil")
    if declared_controls and control not in declared_controls:
        raise ConfigError(value_path, f"Control {control!r} fehlt im Control-Inventar")
    value_controls.add(control)
    note = midi_note(require(value, "note", value_path), f"{value_path}.note")
    if note in used_notes:
        raise ConfigError(
            value_path,
            f"MIDI-Note {note} wird bereits von einer Taste oder einem Encoder verwendet",
        )
    used_notes.add(note)
    kind = choice(value.get("kind", "fader"), f"{value_path}.kind", {"fader", "encoder"})
    return MidiValueProfile(control, note, kind)


def parse_midi_values(
    item: Mapping[str, Any],
    item_path: str,
    declared_controls: set[str],
    used_notes: set[int],
) -> list[MidiValueProfile]:
    """``used_notes`` is updated with every note a value control takes."""

    raw_list = item.get("midi_values", [])
    if not isinstance(raw_list, list):
        raise ConfigError(f"{item_path}.midi_values", "muss ein Array of Tables sein")
    value_controls: set[str] = set()
    return [
        _parse_midi_value(
            raw_value,
            f"{item_path}.midi_values[{index}]",
            declared_controls,
            value_controls,
            used_notes,
        )
        for index, raw_value in enumerate(raw_list)
    ]


def _parse_bank_notes(
    bank_item: Mapping[str, Any], bank_path: str, declared_controls: set[str]
) -> dict[int, str]:
    bank_notes_raw = table(bank_item.get("notes", {}), f"{bank_path}.notes")
    bank_notes: dict[int, str] = {}
    for note_key, control in bank_notes_raw.items():
        note_path = f"{bank_path}.notes.{note_key}"
        note = midi_note(note_key, note_path)
        if note in bank_notes:
            raise ConfigError(note_path, f"MIDI-Note {note} ist doppelt")
        control = string(control, note_path)
        if control not in declared_controls:
            raise ConfigError(
                note_path, f"Control {control!r} fehlt im Control-Inventar"
            )
        bank_notes[note] = control
    return bank_notes


def _parse_bank(
    raw_bank: Any,
    bank_path: str,
    controls: list[ControlProfile],
    declared_controls: set[str],
    seen_numbers: set[int],
    seen_channels: set[int],
) -> BankProfile:
    bank_item = table(raw_bank, bank_path)
    reject_unknown(bank_item, {"number", "channel", "notes"}, bank_path)
    number = int_(require(bank_item, "number", bank_path), f"{bank_path}.number")
    if not 1 <= number <= 16:
        raise ConfigError(f"{bank_path}.number", "muss zwischen 1 und 16 liegen")
    if number in seen_numbers:
        raise ConfigError(f"{bank_path}.number", f"Bank {number} ist doppelt")
    seen_numbers.add(number)
    channel = int_(bank_item.get("channel", number), f"{bank_path}.channel")
    if not 1 <= channel <= 16:
        raise ConfigError(f"{bank_path}.channel", "muss zwischen 1 und 16 liegen")
    if channel in seen_channels:
        raise ConfigError(
            f"{bank_path}.channel",
            f"MIDI-Kanal {channel} wird bereits von einer anderen Bank verwendet",
        )
    seen_channels.add(channel)
    if not controls:
        raise ConfigError(bank_path, "eine Bank erfordert ein Control-Inventar im Profil")
    return BankProfile(
        number, channel, _parse_bank_notes(bank_item, bank_path, declared_controls)
    )


def parse_banks(
    item: Mapping[str, Any],
    item_path: str,
    controls: list[ControlProfile],
    declared_controls: set[str],
) -> list[BankProfile]:
    """Banks of a profile: written out, or ``bank_count`` generated plus overrides."""

    banks_raw = item.get("banks", [])
    if not isinstance(banks_raw, list):
        raise ConfigError(f"{item_path}.banks", "muss ein Array of Tables sein")
    count = _bank_count(item, item_path)
    seen_numbers: set[int] = set()
    seen_channels: set[int] = set()
    banks = []
    for index, raw_bank in enumerate(banks_raw):
        bank_path = f"{item_path}.banks[{index}]"
        bank = _parse_bank(
            raw_bank, bank_path, controls, declared_controls, seen_numbers, seen_channels
        )
        if count is not None and bank.number > count:
            raise ConfigError(
                f"{bank_path}.number",
                f"Bank {bank.number} liegt über bank_count = {count}",
            )
        banks.append(bank)
    if count is None:
        return banks
    return _with_generated_banks(banks, count, item_path, controls, seen_channels)


def _bank_count(item: Mapping[str, Any], item_path: str) -> int | None:
    if "bank_count" not in item:
        return None
    path = f"{item_path}.bank_count"
    count = int_(item["bank_count"], path)
    if not 1 <= count <= 16:
        raise ConfigError(path, "muss zwischen 1 und 16 liegen")
    return count


def _with_generated_banks(
    explicit: list[BankProfile],
    count: int,
    item_path: str,
    controls: list[ControlProfile],
    seen_channels: set[int],
) -> list[BankProfile]:
    """Banks 1..count (channel = number, no notes) where none is written out."""

    path = f"{item_path}.bank_count"
    if not controls:
        raise ConfigError(path, "eine Bank erfordert ein Control-Inventar im Profil")
    by_number = {bank.number: bank for bank in explicit}
    for number in range(1, count + 1):
        if number in by_number:
            continue
        if number in seen_channels:
            raise ConfigError(
                path,
                f"die erzeugte Bank {number} braucht MIDI-Kanal {number}, den eine "
                "ausdrücklich definierte Bank bereits verwendet",
            )
        by_number[number] = BankProfile(number, number, {})
    return [by_number[number] for number in sorted(by_number)]
