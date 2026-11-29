"""Device profiles: schema dataclasses and the ``[profiles]`` parser."""

from __future__ import annotations

from .model import (
    BankProfile,
    ControlProfile,
    EncoderProfile,
    LedFeedbackProfile,
    MidiEncoderProfile,
    MidiValueProfile,
    ProfileConfig,
)
from .parse import parse_profiles

__all__ = [
    "BankProfile",
    "ControlProfile",
    "EncoderProfile",
    "LedFeedbackProfile",
    "MidiEncoderProfile",
    "MidiValueProfile",
    "ProfileConfig",
    "parse_profiles",
]
