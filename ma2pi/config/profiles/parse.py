from __future__ import annotations

from typing import Any, Mapping

from ...palette import PALETTE
from ..errors import ConfigError
from ..fields import bool_, choice, float_, int_, midi_note, midi_velocity, reject_unknown, require, string, table
from ..profiles.model import BankProfile, ControlProfile, EncoderProfile, LedFeedbackProfile, MidiEncoderProfile, MidiValueProfile, ProfileConfig


def parse_profiles(raw: Any) -> Mapping[str, ProfileConfig]:
    path = "profiles"
    data = table(raw, path)
    if not data:
        raise ConfigError(path, "mindestens ein Profil konfigurieren")
    profiles: dict[str, ProfileConfig] = {}
    global_encoder_ids: set[int] = set()
    control_owner: dict[str, str] = {}
    for name, entry in data.items():
        item_path = f"{path}.{name}"
        item = table(entry, item_path)
        reject_unknown(
            item,
            {
                "keys",
                "encoders",
                "notes",
                "midi_encoders",
                "midi_values",
                "controls",
                "banks",
                "led_feedback",
            },
            item_path,
        )
        keys_raw = table(item.get("keys", {}), f"{item_path}.keys")
        keys: dict[str, str] = {}
        for code, control in keys_raw.items():
            control = string(control, f"{item_path}.keys.{code}")
            keys[code] = control

        controls_raw = item.get("controls", [])
        if not isinstance(controls_raw, list):
            raise ConfigError(f"{item_path}.controls", "muss ein Array of Tables sein")
        controls: list[ControlProfile] = []
        seen_control_ids: set[str] = set()
        for index, raw_control in enumerate(controls_raw):
            control_path = f"{item_path}.controls[{index}]"
            control_item = table(raw_control, control_path)
            reject_unknown(
                control_item, {"id", "kind", "label", "encoder_id"}, control_path
            )
            control_id = string(
                require(control_item, "id", control_path), f"{control_path}.id"
            )
            if control_id in seen_control_ids:
                raise ConfigError(
                    f"{control_path}.id", f"Control {control_id!r} doppelt im Profil"
                )
            seen_control_ids.add(control_id)
            kind = choice(
                control_item.get("kind", "button"),
                f"{control_path}.kind",
                {"button", "fader", "poti", "encoder", "relative-encoder"},
            )
            label = control_item.get("label")
            if label is not None:
                label = string(label, f"{control_path}.label", allow_empty=True)
            ctrl_enc_id: int | None = None
            if "encoder_id" in control_item:
                if kind != "relative-encoder":
                    raise ConfigError(
                        f"{control_path}.encoder_id",
                        'nur bei kind = "relative-encoder" erlaubt',
                    )
                ctrl_enc_id = int_(
                    control_item["encoder_id"], f"{control_path}.encoder_id"
                )
                if ctrl_enc_id <= 0:
                    raise ConfigError(
                        f"{control_path}.encoder_id", "muss größer 0 sein"
                    )
            elif kind == "relative-encoder" and control_id.startswith("encoder."):
                suffix = control_id[len("encoder.") :]
                if suffix.isdigit() and int(suffix) > 0:
                    ctrl_enc_id = int(suffix)
            controls.append(ControlProfile(control_id, kind, label, ctrl_enc_id))
        declared_controls = {control.id for control in controls}
        encoders_raw = item.get("encoders", [])
        if not isinstance(encoders_raw, list):
            raise ConfigError(f"{item_path}.encoders", "muss ein Array of Tables sein")
        encoders: list[EncoderProfile] = []
        seen_ids: set[int] = set()
        seen_controls: set[str] = set()
        for index, raw_encoder in enumerate(encoders_raw):
            enc_path = f"{item_path}.encoders[{index}]"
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
            if enc_id in global_encoder_ids:
                raise ConfigError(
                    f"{enc_path}.id",
                    f"Encoder-ID {enc_id} ist bereits in einem anderen Profil definiert",
                )
            seen_ids.add(enc_id)
            global_encoder_ids.add(enc_id)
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
            direction = int_(enc.get("direction", 1), f"{enc_path}.direction")
            if direction not in (-1, 1):
                raise ConfigError(f"{enc_path}.direction", "muss 1 oder -1 sein")
            threshold = float_(enc.get("threshold", 0.0), f"{enc_path}.threshold")
            if threshold < 0:
                raise ConfigError(f"{enc_path}.threshold", "darf nicht negativ sein")
            encoders.append(EncoderProfile(enc_id, control, detents, direction, threshold))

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

        midi_encoders_raw = item.get("midi_encoders", [])
        if not isinstance(midi_encoders_raw, list):
            raise ConfigError(f"{item_path}.midi_encoders", "muss ein Array of Tables sein")
        midi_encoders: list[MidiEncoderProfile] = []
        used_notes = set(notes)
        for index, raw_encoder in enumerate(midi_encoders_raw):
            enc_path = f"{item_path}.midi_encoders[{index}]"
            enc = table(raw_encoder, enc_path)
            reject_unknown(
                enc,
                {"id", "note", "cw_velocity", "ccw_velocity", "direction"},
                enc_path,
            )
            enc_id = int_(require(enc, "id", enc_path), f"{enc_path}.id")
            if enc_id <= 0:
                raise ConfigError(f"{enc_path}.id", "muss größer 0 sein")
            if enc_id in global_encoder_ids:
                raise ConfigError(
                    f"{enc_path}.id",
                    f"Encoder-ID {enc_id} ist bereits in einem anderen Profil definiert",
                )
            global_encoder_ids.add(enc_id)
            note = midi_note(require(enc, "note", enc_path), f"{enc_path}.note")
            if note in used_notes:
                raise ConfigError(
                    enc_path,
                    f"MIDI-Note {note} wird bereits von einer Taste oder einem Encoder verwendet",
                )
            used_notes.add(note)
            cw_velocity = midi_velocity(
                enc.get("cw_velocity", 127), f"{enc_path}.cw_velocity"
            )
            ccw_velocity = midi_velocity(
                enc.get("ccw_velocity", 1), f"{enc_path}.ccw_velocity"
            )
            if cw_velocity == ccw_velocity:
                raise ConfigError(
                    enc_path, "cw_velocity und ccw_velocity müssen verschieden sein"
                )
            direction = int_(enc.get("direction", 1), f"{enc_path}.direction")
            if direction not in (-1, 1):
                raise ConfigError(f"{enc_path}.direction", "muss 1 oder -1 sein")
            midi_encoders.append(
                MidiEncoderProfile(
                    enc_id, note, cw_velocity, ccw_velocity, direction
                )
            )

        midi_values_raw = item.get("midi_values", [])
        if not isinstance(midi_values_raw, list):
            raise ConfigError(f"{item_path}.midi_values", "muss ein Array of Tables sein")
        midi_values: list[MidiValueProfile] = []
        value_controls: set[str] = set()
        for index, raw_value in enumerate(midi_values_raw):
            value_path = f"{item_path}.midi_values[{index}]"
            value = table(raw_value, value_path)
            reject_unknown(value, {"control", "note", "kind"}, value_path)
            control = string(require(value, "control", value_path), f"{value_path}.control")
            if control in value_controls:
                raise ConfigError(value_path, f"Control {control!r} doppelt im Profil")
            if declared_controls and control not in declared_controls:
                raise ConfigError(
                    value_path, f"Control {control!r} fehlt im Control-Inventar"
                )
            value_controls.add(control)
            note = midi_note(require(value, "note", value_path), f"{value_path}.note")
            if note in used_notes:
                raise ConfigError(
                    value_path,
                    f"MIDI-Note {note} wird bereits von einer Taste oder einem Encoder verwendet",
                )
            used_notes.add(note)
            kind = choice(value.get("kind", "fader"), f"{value_path}.kind", {"fader", "encoder"})
            midi_values.append(MidiValueProfile(control, note, kind))

        banks_raw = item.get("banks", [])
        if not isinstance(banks_raw, list):
            raise ConfigError(f"{item_path}.banks", "muss ein Array of Tables sein")
        banks: list[BankProfile] = []
        seen_bank_numbers: set[int] = set()
        seen_channels: set[int] = set()
        for index, raw_bank in enumerate(banks_raw):
            bank_path = f"{item_path}.banks[{index}]"
            bank_item = table(raw_bank, bank_path)
            reject_unknown(bank_item, {"number", "channel", "notes"}, bank_path)
            number = int_(require(bank_item, "number", bank_path), f"{bank_path}.number")
            if not 1 <= number <= 16:
                raise ConfigError(f"{bank_path}.number", "muss zwischen 1 und 16 liegen")
            if number in seen_bank_numbers:
                raise ConfigError(f"{bank_path}.number", f"Bank {number} ist doppelt")
            seen_bank_numbers.add(number)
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
                raise ConfigError(
                    bank_path, "eine Bank erfordert ein Control-Inventar im Profil"
                )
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
            banks.append(BankProfile(number, channel, bank_notes))

        if banks and (notes or midi_encoders or midi_values):
            raise ConfigError(
                item_path,
                "Bänke und flache Noten schließen sich aus; Noten je Bank definieren",
            )

        # Check explicit integer encoder IDs for banked relative-encoder controls first;
        # automatic IDs are assigned in a second pass after every explicit ID is registered.
        if banks and controls:
            for ctrl in controls:
                if ctrl.kind == "relative-encoder" and ctrl.encoder_id is not None:
                    if ctrl.encoder_id in global_encoder_ids:
                        raise ConfigError(
                            f"{item_path}.controls",
                            f"Encoder-ID {ctrl.encoder_id} ist bereits in einem anderen Profil definiert",
                        )
                    global_encoder_ids.add(ctrl.encoder_id)

        led_feedback: LedFeedbackProfile | None = None
        if "led_feedback" in item:
            fb_path = f"{item_path}.led_feedback"
            fb_raw = table(item["led_feedback"], fb_path)
            reject_unknown(
                fb_raw,
                {
                    "protocol",
                    "led_notes",
                    "enabled",
                    "frame_interval_ms",
                    "refresh_interval_ms",
                    "bright_level",
                    "dark_level",
                    "colors",
                },
                fb_path,
            )
            protocol = choice(
                fb_raw.get("protocol", "midicraft-v2"),
                f"{fb_path}.protocol",
                {"midicraft-v2", "asl-mk2"},
            )
            if protocol != "asl-mk2":
                for key in ("bright_level", "dark_level", "colors"):
                    if key in fb_raw:
                        raise ConfigError(
                            f"{fb_path}.{key}", "gilt nur für protocol = \"asl-mk2\""
                        )
            levels: dict[str, int] = {}
            for key, default in (("bright_level", 127), ("dark_level", 25)):
                level = int_(fb_raw.get(key, default), f"{fb_path}.{key}")
                if not 0 <= level <= 127:
                    raise ConfigError(f"{fb_path}.{key}", "muss zwischen 0 und 127 liegen")
                levels[key] = level
            colors_raw = table(fb_raw.get("colors", {}), f"{fb_path}.colors")
            colors: list[tuple[str, int]] = []
            for color_name, raw_index in colors_raw.items():
                color_path = f"{fb_path}.colors.{color_name}"
                if color_name not in PALETTE:
                    raise ConfigError(
                        color_path,
                        f"unbekannte Farbe {color_name!r}; erlaubt: {', '.join(PALETTE)}",
                    )
                color_index = int_(raw_index, color_path)
                if not 0 <= color_index <= 127:
                    raise ConfigError(color_path, "muss zwischen 0 und 127 liegen")
                colors.append((color_name, color_index))
            led_enabled = bool_(fb_raw.get("enabled", True), f"{fb_path}.enabled")
            frame_interval_ms = int_(
                fb_raw.get("frame_interval_ms", 20), f"{fb_path}.frame_interval_ms"
            )
            if not 1 <= frame_interval_ms <= 500:
                raise ConfigError(
                    f"{fb_path}.frame_interval_ms", "muss zwischen 1 und 500 liegen"
                )
            refresh_interval_ms = int_(
                fb_raw.get("refresh_interval_ms", 0), f"{fb_path}.refresh_interval_ms"
            )
            if refresh_interval_ms != 0 and not 200 <= refresh_interval_ms <= 60000:
                raise ConfigError(
                    f"{fb_path}.refresh_interval_ms",
                    "muss 0 (aus) oder zwischen 200 und 60000 liegen",
                )
            led_notes_raw = fb_raw.get("led_notes")
            led_notes: tuple[int, ...] | None = None
            if led_notes_raw is not None:
                if not isinstance(led_notes_raw, list):
                    raise ConfigError(f"{fb_path}.led_notes", "muss ein Array sein")
                profile_notes = set(notes)
                for bank in banks:
                    profile_notes.update(bank.notes)
                parsed: list[int] = []
                seen_led_notes: set[int] = set()
                for index, raw_note in enumerate(led_notes_raw):
                    note_path = f"{fb_path}.led_notes[{index}]"
                    note = midi_note(raw_note, note_path)
                    if note in seen_led_notes:
                        raise ConfigError(note_path, f"MIDI-Note {note} ist doppelt")
                    if note not in profile_notes:
                        raise ConfigError(
                            note_path, f"MIDI-Note {note} gehört nicht zum Profil"
                        )
                    seen_led_notes.add(note)
                    parsed.append(note)
                led_notes = tuple(parsed)
            led_feedback = LedFeedbackProfile(
                protocol,
                led_notes,
                led_enabled,
                frame_interval_ms,
                levels["bright_level"],
                levels["dark_level"],
                tuple(colors),
                refresh_interval_ms,
            )

        if not controls:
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
            controls = [
                ControlProfile(control_id, kind) for control_id, kind in derived.items()
            ]

        profile_controls = {control.id for control in controls}
        profile_controls.update(keys.values())
        profile_controls.update(notes.values())
        profile_controls.update(value.control for value in midi_values)
        for control_id in sorted(profile_controls):
            previous = control_owner.get(control_id)
            if previous is not None:
                raise ConfigError(
                    f"{item_path}.controls",
                    f"Control {control_id!r} ist bereits in Profil {previous!r} definiert",
                )
            control_owner[control_id] = name

        profiles[name] = ProfileConfig(
            keys=keys,
            encoders=tuple(encoders),
            notes=notes,
            midi_encoders=tuple(midi_encoders),
            midi_values=tuple(midi_values),
            controls=tuple(controls),
            banks=tuple(banks),
            led_feedback=led_feedback,
        )

    next_auto_id = 1
    for name, profile in list(profiles.items()):
        if not profile.banks or not profile.controls:
            continue
        if not any(
            ctrl.kind == "relative-encoder" and ctrl.encoder_id is None
            for ctrl in profile.controls
        ):
            continue
        resolved_controls: list[ControlProfile] = []
        for ctrl in profile.controls:
            if ctrl.kind == "relative-encoder" and ctrl.encoder_id is None:
                while next_auto_id in global_encoder_ids:
                    next_auto_id += 1
                chosen_id = next_auto_id
                next_auto_id += 1
                global_encoder_ids.add(chosen_id)
                resolved_controls.append(
                    ControlProfile(ctrl.id, ctrl.kind, ctrl.label, chosen_id)
                )
            else:
                resolved_controls.append(ctrl)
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
    return profiles
