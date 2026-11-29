"""``led_feedback`` of one profile."""

from __future__ import annotations

from typing import Any, Mapping

from ...palette import PALETTE
from ..errors import ConfigError
from ..fields import bool_, choice, int_, midi_note, reject_unknown, table
from .model import BankProfile, LedFeedbackProfile

_KEYS = {
    "protocol",
    "led_notes",
    "enabled",
    "frame_interval_ms",
    "refresh_interval_ms",
    "bright_level",
    "dark_level",
    "colors",
}


def _parse_levels(fb_raw: Mapping[str, Any], fb_path: str) -> tuple[int, int]:
    levels: list[int] = []
    for key, default in (("bright_level", 127), ("dark_level", 25)):
        level = int_(fb_raw.get(key, default), f"{fb_path}.{key}")
        if not 0 <= level <= 127:
            raise ConfigError(f"{fb_path}.{key}", "muss zwischen 0 und 127 liegen")
        levels.append(level)
    return levels[0], levels[1]


def _parse_colors(fb_raw: Mapping[str, Any], fb_path: str) -> tuple[tuple[str, int], ...]:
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
    return tuple(colors)


def _parse_intervals(fb_raw: Mapping[str, Any], fb_path: str) -> tuple[bool, int, int]:
    enabled = bool_(fb_raw.get("enabled", True), f"{fb_path}.enabled")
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
    return enabled, frame_interval_ms, refresh_interval_ms


def _parse_led_notes(
    fb_raw: Mapping[str, Any],
    fb_path: str,
    notes: Mapping[int, str],
    banks: list[BankProfile],
) -> tuple[int, ...] | None:
    led_notes_raw = fb_raw.get("led_notes")
    if led_notes_raw is None:
        return None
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
            raise ConfigError(note_path, f"MIDI-Note {note} gehört nicht zum Profil")
        seen_led_notes.add(note)
        parsed.append(note)
    return tuple(parsed)


def parse_led_feedback(
    item: Mapping[str, Any],
    item_path: str,
    notes: Mapping[int, str],
    banks: list[BankProfile],
) -> LedFeedbackProfile | None:
    if "led_feedback" not in item:
        return None
    fb_path = f"{item_path}.led_feedback"
    fb_raw = table(item["led_feedback"], fb_path)
    reject_unknown(fb_raw, _KEYS, fb_path)
    protocol = choice(
        fb_raw.get("protocol", "midicraft-v2"),
        f"{fb_path}.protocol",
        {"midicraft-v2", "asl-mk2"},
    )
    if protocol != "asl-mk2":
        for key in ("bright_level", "dark_level", "colors"):
            if key in fb_raw:
                raise ConfigError(
                    f"{fb_path}.{key}", 'gilt nur für protocol = "asl-mk2"'
                )
    bright_level, dark_level = _parse_levels(fb_raw, fb_path)
    colors = _parse_colors(fb_raw, fb_path)
    enabled, frame_interval_ms, refresh_interval_ms = _parse_intervals(fb_raw, fb_path)
    led_notes = _parse_led_notes(fb_raw, fb_path, notes, banks)
    return LedFeedbackProfile(
        protocol,
        led_notes,
        enabled,
        frame_interval_ms,
        bright_level,
        dark_level,
        colors,
        refresh_interval_ms,
    )
