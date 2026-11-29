"""LED encodings per protocol (Midicraft v2, ASL MK2) and colour matching."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Mapping, Protocol

from ..led_output import ENABLE as ASL_ENABLE
from ..palette import PALETTE, PALETTE_RGB

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ..config import LedFeedbackProfile

#: Velocity base per LED mode (``midicraft-v2``).
MODE_BASE: dict[str, int] = {"off": 0, "dark": 1, "bright": 17}

#: ASL colour index per palette colour.  The index is RGB with two bits per
#: channel (``16·R + 4·G + B``, bit 6 is ignored); every entry was checked on
#: the device on 2026-11-26.
ASL_DEFAULT_COLORS: dict[str, int] = {
    "white": 127,
    "red": 48,
    "orange": 52,
    "yellow": 60,
    "yellowgreen": 44,
    "green": 12,
    "seagreen": 14,
    "cyan": 15,
    "lavender": 43,
    "blue": 3,
    "violet": 35,
    "magenta": 51,
    "pink": 59,
    "cto": 62,
    "ctb": 47,
}

#: MIDI status byte for note-on on channel 1.
NOTE_ON = 0x90


def palette_index(name: str) -> int:
    """Return the palette index for a configured colour name."""

    return PALETTE.index(name)


def nearest_color(value: Any) -> int | None:
    """Map a ``#rrggbb`` string to the closest palette index."""

    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    if text.startswith("#"):
        text = text[1:]
    if len(text) != 6:
        return None
    try:
        rgb = tuple(int(text[offset : offset + 2], 16) for offset in (0, 2, 4))
    except ValueError:
        return None
    if rgb == (0, 0, 0):
        return None
    best_index = 0
    best_distance = float("inf")
    for index, name in enumerate(PALETTE):
        distance = sum(
            (channel - target) ** 2
            for channel, target in zip(rgb, PALETTE_RGB[name])
        )
        if distance < best_distance:
            best_distance = float(distance)
            best_index = index
    return best_index


def led_velocity(
    running: bool,
    color: int | None,
    off_state: str,
    fallback: int,
) -> int:
    """Return the velocity for one executor LED."""

    index = fallback if color is None else color
    if running:
        return MODE_BASE["bright"] + index
    if off_state == "off":
        return MODE_BASE["off"]
    return MODE_BASE["dark"] + index

#: What the feedback remembers per LED; compared to suppress repeats.
LedState = int | tuple[int, int]


class LedEncoder(Protocol):
    #: Sent once before the first frame after a device was (re)opened.
    preamble: bytes

    def state(
        self, running: bool, color: int | None, off_state: str, fallback: int
    ) -> LedState: ...

    def off(self) -> LedState: ...

    def frame(self, channel: int, note: int, state: LedState) -> bytes: ...


class MidicraftEncoder:
    """``midicraft-v2``: one note-on on the bank channel."""

    preamble = b""

    def state(
        self, running: bool, color: int | None, off_state: str, fallback: int
    ) -> LedState:
        return led_velocity(running, color, off_state, fallback)

    def off(self) -> LedState:
        return MODE_BASE["off"]

    def frame(self, channel: int, note: int, state: LedState) -> bytes:
        assert isinstance(state, int)
        return bytes((NOTE_ON | ((channel - 1) & 0x0F), note, state))


class AslEncoder:
    """``asl-mk2``: brightness on channel 1, colour index on channel 2."""

    preamble = ASL_ENABLE

    def __init__(self, bright: int, dark: int, colors: Mapping[str, int]) -> None:
        table = {**ASL_DEFAULT_COLORS, **colors}
        self._indices = tuple(table[name] for name in PALETTE)
        self._bright = bright
        self._dark = dark

    def state(
        self, running: bool, color: int | None, off_state: str, fallback: int
    ) -> LedState:
        index = self._indices[fallback if color is None else color]
        if running:
            return (self._bright, index)
        if off_state == "off":
            return (0, index)
        return (self._dark, index)

    def off(self) -> LedState:
        return (0, self._indices[0])

    def frame(self, channel: int, note: int, state: LedState) -> bytes:
        assert isinstance(state, tuple)
        brightness, index = state
        return bytes((NOTE_ON, note, brightness, NOTE_ON | 1, note, index))


_MIDICRAFT = MidicraftEncoder()


def encoder_for(feedback: "LedFeedbackProfile") -> LedEncoder:
    """Return the LED encoder for a profile's ``led_feedback`` table."""

    if feedback.protocol == "asl-mk2":
        return AslEncoder(
            feedback.bright_level, feedback.dark_level, dict(feedback.colors)
        )
    return _MIDICRAFT
