"""Bank handling of ``ExecutorFeedback``: LEDs follow the shown bank, the active one is flashed."""

from __future__ import annotations

from typing import Any

from .encoders import _MIDICRAFT, palette_index
from .overlay import Overlay, plan_indicator
from .targets import build_dark_leds, build_feedback_targets


class BankIndicatorMixin:
    """Part of ``ExecutorFeedback``; uses its state (config, targets, outbox, ...)."""

    def set_banks(self, banks: Any) -> None:
        """Adopt the ``BankState``; the LEDs follow the bank a device shows."""

        self.banks = banks
        self.set_config(self.config)

    def bank_changed(self, change: Any) -> None:
        """A bank changed: show the active bank's LEDs, poll right away.

        ``reload`` changes arrive before the new config reaches ``set_config``,
        which rebuilds everything itself.
        """

        if change.source == "reload":
            return
        device = change.device
        self._targets, self._blocks = build_feedback_targets(self.config, self.banks)
        self._dark = build_dark_leds(self.config, self._targets, self.banks)
        self._poller.set_feedback_blocks(self._blocks)
        for key in [k for k in self._desired if k[0] == device]:
            del self._desired[key]
        self._overlays.pop(device, None)
        if change.shown != change.previous_shown:
            for key in [k for k in self._last if k[0] == device]:
                self._last.pop(key, None)
            self._outbox.pop(device, None)
            self._requeue_graph_leds(device)
        if change.active != change.previous_active or self._holds.get(device):
            self._start_overlay(device)
        self._poll_now.set()
        self._wake.set()

    def _start_overlay(self, device: str) -> None:
        """Light column ``active`` of the device for ``bank_indicator_ms``.

        While a graph node holds the indicator it has no end: it lasts until the
        last holder lets go.
        """

        feedback = self.config.feedback
        if self.banks is None or not feedback.enabled or feedback.bank_indicator_ms <= 0:
            return
        if device not in self._devices:
            return
        plan = plan_indicator(
            self.config,
            self.banks,
            device,
            [*self._targets, *self._dark],
            {note for dev, note in self._graph_leds if dev == device},
        )
        if plan is None:
            return
        keys, lit = plan
        encoder = self._encoders.get(device, _MIDICRAFT)
        color = palette_index(feedback.bank_indicator_color)
        on = encoder.state(True, color, feedback.off_state, color)
        off = encoder.off()
        self._overlays[device] = Overlay(
            until=None
            if self._holds.get(device)
            else self._clock() + feedback.bank_indicator_ms / 1000.0,
            keys=keys,
            lit=lit,
        )
        for channel, note in keys:
            self._send_led(
                device, channel, note, on if (channel, note) in lit else off, "Bank"
            )

    def hold_bank_indicator(self, owner: str, device: str, held: bool) -> None:
        """A graph node (``bank.indicator``) starts or stops holding the indicator of ``device``."""

        owners = self._holds.setdefault(device, set())
        if held:
            owners.add(owner)
            overlay = self._overlays.get(device)
            if overlay is not None:
                overlay.until = None
            else:
                self._start_overlay(device)
            self._wake.set()
            return
        owners.discard(owner)
        self._drop_hold(device)

    def release_bank_indicators(self, prefix: str) -> None:
        """Every owner that starts with ``prefix`` lets go (graph swap, stop or connection loss)."""

        for device in list(self._holds):
            owners = self._holds[device]
            owners.difference_update({o for o in owners if o.startswith(prefix)})
            self._drop_hold(device)

    def _drop_hold(self, device: str) -> None:
        if self._holds.get(device):
            return
        self._holds.pop(device, None)
        overlay = self._overlays.get(device)
        if overlay is not None and overlay.until is None:
            self._end_overlay(device)

    def _expire_overlays(self) -> None:
        """End indicators that ran out; every LED returns to its wish."""

        now = self._clock()
        for device in [
            d for d, o in self._overlays.items() if o.until is not None and o.until <= now
        ]:
            self._end_overlay(device)

    def _end_overlay(self, device: str) -> None:
        overlay = self._overlays.pop(device)
        encoder = self._encoders.get(device, _MIDICRAFT)
        for channel, note in overlay.keys:
            state = self._desired.get(
                self._led_cache_key(device, channel, note), encoder.off()
            )
            self._send_led(device, channel, note, state, "Bank-Ende")
