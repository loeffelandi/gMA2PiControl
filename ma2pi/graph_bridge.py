"""``GraphBridge``: the signal graph's outputs on the daemon's secured paths.

Implements ``GraphSinks`` with the mapping engine (console keys with owners,
encoder accumulation), the playback router, the client and the LED outputs.
The graph never sends a frame on its own.
"""

from __future__ import annotations

import logging
from typing import Callable

from .events import InputEvent

LOGGER = logging.getLogger("ma2pi.graph")


class GraphBridge:
    """Adapter from graph effects to engine, playback router, client and LEDs."""

    def __init__(self, engine, playback, feedback, led_holder: dict, banks=None) -> None:
        self._engine = engine
        self._playback = playback
        self._feedback = feedback
        self._led_holder = led_holder
        self._banks = banks
        #: Re-injects an event into playback router and mapping (set by the pipeline).
        self.rest: Callable[[InputEvent], None] | None = None
        #: Devices whose LEDs only the ``[led]`` output may drive (shown once it opens).
        self.led_devices: Callable[[], set[str]] = set
        #: LEDs the graph wants shown: ``(device, note) -> (colour, level)``.
        self._leds: dict[tuple[str, int], tuple[int, int]] = {}

    # -- console keys and commands --------------------------------------------

    def key_press(self, owner: str, keyname: str) -> None:
        self._engine.acquire_owner_key(owner, keyname)

    def key_release(self, owner: str, keyname: str, *, send: bool = True) -> None:
        self._engine.release_owner_key(owner, keyname, send=send)

    def command(self, text: str) -> None:
        self._engine.sink.command(text)

    def screen_shortcut(self, screen: int) -> None:
        self._engine.sink.screen_shortcut(screen)

    # -- encoders ----------------------------------------------------------------

    def encoder_turn(self, owner, slot, attribute, delta, screen, resolution) -> None:
        self._engine.feed_owner_encoder(owner, slot, attribute, delta, screen, resolution)

    def encoder_press(self, owner: str, slot: int, screen: bool, pressed: bool, *, send: bool = True) -> None:
        if pressed:
            self._engine.acquire_owner_press(owner, slot, screen)
        else:
            self._engine.release_owner_press(owner, slot, screen, send=send)

    def encoder_resolution(self, slot: int, screen: bool) -> None:
        self._engine.flush_all(self._engine._clock())
        self._engine.sink.encoder_resolution(slot, screen)

    # -- playback ----------------------------------------------------------------

    def playback_button(self, owner, page, executor, button, transport, pressed, *, send=True) -> None:
        self._playback.graph_button(owner, page, executor, button, transport, pressed, send=send)

    def playback_fader(self, owner: str, page: int | str, executor: int, value: float) -> None:
        self._playback.graph_fader(page, executor, value)

    # -- standard assignment --------------------------------------------------------

    def default_event(self, event: InputEvent, *, send: bool = True) -> None:
        if self.rest is not None:
            self.rest(event)

    # -- software banks -----------------------------------------------------------

    def bank_select(self, owner: str, device: str, bank: int) -> None:
        if self._banks is not None:
            self._banks.set(device, bank)

    def bank_indicator(self, owner: str, device: str, held: bool, *, send: bool = True) -> None:
        self._feedback.hold_bank_indicator(owner, device, held)

    # -- LEDs ----------------------------------------------------------------------

    def led(self, owner: str, device: str, note: int, color: int, level: int) -> None:
        self._leds[(device, note)] = (color, level)
        self._show(device, note, color, level)

    def _show(self, device: str, note: int, color: int, level: int) -> None:
        output = self._led_holder.get("led")
        if output is not None and self._led_holder.get("device") == device:
            output.set_button(note, color, level)
            return
        if device in self.led_devices():
            return  # shown by ``resend_leds`` as soon as the LED output opens
        self._feedback.set_graph_led(device, note, color, level)

    def resend_leds(self, device: str) -> None:
        """The LED output of ``device`` was (re)opened: show every wanted state again."""

        for (dev, note), (color, level) in list(self._leds.items()):
            if dev == device:
                self._show(dev, note, color, level)

    def forget_leds(self) -> None:
        self._leds.clear()
        self._feedback.forget_graph_leds()

    # -- release -------------------------------------------------------------------

    def release_owners(self, prefix: str, *, send: bool = True) -> None:
        self._playback.release_owners(prefix, send=send)
        self._engine.release_owners(prefix, send=send)
        self._feedback.release_bank_indicators(prefix)

