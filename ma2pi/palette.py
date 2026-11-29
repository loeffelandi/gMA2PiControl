"""Colour tables shared by config parsing, LED output and feedback.

Leaf module: it imports nothing from the package, so ``ma2pi.config`` can use
it without cycles.
"""

from __future__ import annotations

#: Palette order of the MIDICRAFT firmware; the index is part of the velocity.
PALETTE: tuple[str, ...] = (
    "white",
    "red",
    "orange",
    "yellow",
    "yellowgreen",
    "green",
    "seagreen",
    "cyan",
    "lavender",
    "blue",
    "violet",
    "magenta",
    "pink",
    "cto",
    "ctb",
)

#: Reference colours for matching an appearance colour; CTO stands for warm
#: white and CTB for cool white, so pure white stays white.
PALETTE_RGB: dict[str, tuple[int, int, int]] = {
    "white": (255, 255, 255),
    "red": (255, 0, 0),
    "orange": (255, 128, 0),
    "yellow": (255, 255, 0),
    "yellowgreen": (180, 255, 0),
    "green": (0, 255, 0),
    "seagreen": (0, 255, 128),
    "cyan": (0, 255, 255),
    "lavender": (128, 128, 255),
    "blue": (0, 0, 255),
    "violet": (128, 0, 255),
    "magenta": (255, 0, 255),
    "pink": (255, 128, 255),
    "cto": (255, 200, 130),
    "ctb": (200, 225, 255),
}


#: Colour indices verified on the device.  Other indices are untested.
COLOR_INDICES: dict[str, int] = {
    "green": 8,
    "red": 48,
    "white": 127,
}


def parse_color(value: object) -> int:
    """Accept a colour name or a raw colour index (0…127)."""
    if isinstance(value, str):
        try:
            return COLOR_INDICES[value.lower()]
        except KeyError as exc:
            raise ValueError(
                f"unbekannte Farbe {value!r} (erlaubt: {', '.join(sorted(COLOR_INDICES))})"
            ) from exc
    if isinstance(value, int) and not isinstance(value, bool):
        if not 0 <= value <= 127:
            raise ValueError("Farbindex muss zwischen 0 und 127 liegen")
        return value
    raise ValueError("Farbe muss ein Name oder ein Index (0…127) sein")
