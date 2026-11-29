"""Bank indicator: which LEDs of a device show "bank n" for a moment.

Bank ``n`` lights the LED-capable keys of layout column ``n``.  The layout
(``[layouts]``) is the arrangement the device has on the desk, so column 1 is
the left-most column of keys.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Iterable

from .targets import led_notes_by_bank, led_owned_notes

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ..config import AppConfig
    from ..config.layouts import DeviceLayout


def controls_in_column(layout: "DeviceLayout | None", column: int) -> frozenset[str]:
    """Controls of the cells that cover ``column`` (1-based); empty beyond the layout.

    A cell without ``col`` follows the one before it in its row; a cell with
    ``col`` stands where it says.  Cells spanning several columns cover all.
    """

    if layout is None or column < 1:
        return frozenset()
    found: set[str] = set()
    for row in layout.rows:
        position = 1
        for cell in row.cells:
            start = cell.col if cell.col is not None else position
            position = start + cell.col_span
            if cell.control is not None and start <= column < start + cell.col_span:
                found.add(cell.control)
    return frozenset(found)


@dataclass(slots=True)
class Overlay:
    """The indicator of one device while it is shown."""

    #: when it ends; ``None`` while a graph node holds it (the modifier is down)
    until: float | None
    #: ``(channel, note)`` of every Feedback-owned LED of the shown bank
    keys: tuple[tuple[int, int], ...]
    #: the subset that lights up
    lit: frozenset[tuple[int, int]]


def plan_indicator(
    config: "AppConfig",
    banks: Any,
    device: str,
    leds: Iterable[Any],
    graph_notes: set[int],
) -> tuple[tuple[tuple[int, int], ...], frozenset[tuple[int, int]]] | None:
    """LEDs of the shown bank and the ones that light for the active bank.

    ``leds`` are the targets and dark LEDs of Feedback; notes a graph drives or
    the LED encoder owns (faders, encoder rings) are left alone.  ``None`` when
    nothing would light (no layout, bank beyond the columns, no LED in it).
    """

    entry = config.devices.get(device)
    profile = config.profiles.get(entry.profile) if entry is not None else None
    if profile is None or not profile.banks:
        return None
    active = banks.active(device)
    layout = config.layouts.get(entry.profile)
    if layout is None or active > layout.columns:
        return None
    controls = controls_in_column(layout, active)
    shown = next((b for b in profile.banks if b.number == banks.shown(device)), None)
    if not controls or shown is None:
        return None
    allowed = led_notes_by_bank(profile)[shown.channel]
    owned = {note for dev, note in led_owned_notes(config) if dev == device}
    notes = {
        led.note
        for led in leds
        if led.device == device and led.channel == shown.channel
    }
    keys = tuple(
        (shown.channel, note)
        for note in sorted(notes)
        if note not in graph_notes
        and note not in owned
        and (allowed is None or note in allowed)
    )
    lit = frozenset(key for key in keys if shown.notes.get(key[1]) in controls)
    return (keys, lit) if lit else None
