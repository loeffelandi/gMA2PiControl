"""Executor feedback: poll playback state and drive controller LEDs.

Each MIDI profile picks its LED encoding with ``led_feedback.protocol``:

``midicraft-v2``
    One note-on whose velocity encodes mode and colour, as the official
    Midicraft plugin sends it and as measured on the ENC (2026-11-26):
    ``0`` off, ``1 + index`` static dark, ``17 + index`` static bright, with
    15 palette colours (index 0–14).  Flashing and complementary modes are
    not used.
``asl-mk2``
    ``9F 7F 7F`` once after opening, then per LED two note-ons: channel 1
    carries the brightness, channel 2 the device's colour index.

Colour and running state come from the Web Remote ``playbacks`` response
(``isRun``, ``bC``/``bdC``).

Every name that used to live in ``ma2pi.feedback`` is re-exported.
"""

from __future__ import annotations

from ..palette import PALETTE, PALETTE_RGB
from .encoders import ASL_DEFAULT_COLORS, AslEncoder, LedEncoder, LedState, MODE_BASE, MidicraftEncoder, NOTE_ON, encoder_for, led_velocity, nearest_color, palette_index
from .snapshot import ExecutorState, PlaybackSnapshot, parse_playbacks
from .targets import DarkLed, LedTarget, RequestBlock, _belongs_to_block, _block_key, blocks_from_ranges, build_dark_leds, build_feedback_targets, led_notes_by_bank, led_owned_notes, resolve_playback_target, response_page
from .service import ExecutorFeedback, OUTPUT_STALL_SECONDS

__all__ = [
    "PALETTE",
    "PALETTE_RGB",
    "ASL_DEFAULT_COLORS",
    "AslEncoder",
    "DarkLed",
    "ExecutorFeedback",
    "ExecutorState",
    "LedEncoder",
    "LedState",
    "LedTarget",
    "MODE_BASE",
    "MidicraftEncoder",
    "NOTE_ON",
    "OUTPUT_STALL_SECONDS",
    "PlaybackSnapshot",
    "RequestBlock",
    "_belongs_to_block",
    "_block_key",
    "blocks_from_ranges",
    "build_dark_leds",
    "build_feedback_targets",
    "encoder_for",
    "led_notes_by_bank",
    "led_owned_notes",
    "led_velocity",
    "nearest_color",
    "palette_index",
    "parse_playbacks",
    "resolve_playback_target",
    "response_page",
]
