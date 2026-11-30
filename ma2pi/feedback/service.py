"""``ExecutorFeedback``: polling clock, output queue and LED sending."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import TYPE_CHECKING, Any, Awaitable, Callable

from ..palette import PALETTE
from .encoders import MODE_BASE, AslEncoder, LedEncoder, LedState, _MIDICRAFT, encoder_for, palette_index
from .indicator import BankIndicatorMixin
from .overlay import Overlay
from .snapshot import PlaybackSnapshot
from .targets import (
    DarkLed,
    LedTarget,
    RequestBlock,
    _block_key,
    blocks_from_ranges,
    build_dark_leds,
    build_feedback_targets,
    response_page,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ..config import AppConfig
    from ..topology import ExecutorTopology

LOGGER = logging.getLogger("ma2pi.feedback")

#: Seconds a device may keep written bytes unconsumed before its LED output
#: is paused.  The kernel reports them through the rawmidi status.
OUTPUT_STALL_SECONDS = 2.0

#: Retry gap after a refused write, so a closed device cannot spin the pump.
_RETRY_SECONDS = 0.1

#: Frame gap used when a device has no ``led_feedback`` profile.
_DEFAULT_FRAME_INTERVAL = 0.02


def _frame_intervals(config: "AppConfig") -> dict[str, float]:
    """Minimum gap between two LED frames, per configured MIDI device."""

    result: dict[str, float] = {}
    for name, device in config.devices.items():
        if device.backend != "midi":
            continue
        feedback = config.profiles[device.profile].led_feedback
        if feedback is not None:
            result[name] = feedback.frame_interval_ms / 1000.0
    return result


def _encoders(config: "AppConfig") -> dict[str, LedEncoder]:
    """LED encoder per configured MIDI device with ``led_feedback``."""

    result: dict[str, LedEncoder] = {}
    for name, device in config.devices.items():
        if device.backend != "midi":
            continue
        feedback = config.profiles[device.profile].led_feedback
        if feedback is not None:
            result[name] = encoder_for(feedback)
    return result


def _outbox_key(channel: int, note: int) -> int | tuple[int, int]:
    return note if channel == 1 else (channel, note)


def _unpack_outbox_key(key: int | tuple[int, int]) -> tuple[int, int]:
    if isinstance(key, tuple):
        return key
    return 1, int(key)


class ExecutorFeedback(BankIndicatorMixin):
    """Poll executor states and translate them into controller LED frames."""

    def __init__(
        self,
        config: "AppConfig",
        client: Any,
        midi: Any,
        *,
        dry_run: bool = False,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        timeout: float | None = None,
        topology: "ExecutorTopology | None" = None,
        on_faders: Callable[[PlaybackSnapshot], None] | None = None,
    ) -> None:
        from ..poller import PlaybackPoller
        from ..topology import ExecutorTopology

        self.config = config
        self._client = client
        self._midi = midi
        self._dry_run = dry_run
        self._clock = clock
        self._sleep = sleep
        self.topology = topology if topology is not None else ExecutorTopology()
        self._poller = PlaybackPoller(
            config,
            client,
            self.topology,
            on_answer=self._apply,
            on_graph_answer=self._apply_graph,
            on_faders=on_faders,
            clock=clock,
            timeout=timeout,
        )
        self._targets: list[LedTarget] = []
        self._dark: list[DarkLed] = []
        self._blocks: dict[tuple[int | str, int], RequestBlock] = {}
        self._last: dict[tuple[str, int] | tuple[str, int, int], LedState] = {}
        self._devices: dict[str, tuple[str, int]] = {}
        self._outbox: dict[str, dict[int | tuple[int, int], LedState]] = {}
        #: What every LED should show, without the bank indicator on top.
        self._desired: dict[tuple[str, int] | tuple[str, int, int], LedState] = {}
        #: Bank indicators that are on right now, per device.
        self._overlays: dict[str, Overlay] = {}
        #: Graph nodes (owners) that hold the bank indicator of a device.
        self._holds: dict[str, set[str]] = {}
        #: ``BankState`` of devices with software banks (set by the daemon).
        self.banks: Any = None
        self._poll_now = asyncio.Event()
        self._next_send: dict[str, float] = {}
        self._intervals: dict[str, float] = {}
        self._encoders: dict[str, LedEncoder] = {}
        self._preambled: set[str] = set()
        self._unconsumed_since: dict[str, float] = {}
        self._pending_after_send: dict[str, int] = {}
        self._stalled: set[str] = set()
        #: LEDs a graph is showing (level > 0): ``(device, note) -> (colour, level)``.
        #: Executor feedback keeps its wish and does not send while a note is here.
        self._graph_leds: dict[tuple[str, int], tuple[int, int]] = {}
        #: ``(page, executor)`` the graph reads, and who is told about them.
        self._graph_targets: set[tuple[int | str, int]] = set()
        self._graph_listener: Callable[..., None] | None = None
        self._wake = asyncio.Event()
        self.set_config(config)

    def request_fader_block(self, page: int | str, executor: int) -> None:
        """Queue a playbacks request for the fader block of ``executor``."""

        self._poller.want_fader(page, executor)

    def set_config(self, config: "AppConfig") -> None:
        """Adopt a new configuration and drop all cached LED states."""

        self.config = config
        self._targets, self._blocks = build_feedback_targets(config, self.banks)
        self._dark = build_dark_leds(config, self._targets, self.banks)
        self._intervals = _frame_intervals(config)
        self._encoders = _encoders(config)
        self._last.clear()
        self._desired.clear()
        self._overlays.clear()
        self._holds.clear()
        self._poller.set_config(config, self._blocks)
        self._clear_output(clear_stalled=True)
        self._requeue_graph_leds()

    def reset(self) -> None:
        """Forget cached states, e.g. after a connection loss."""

        self._last.clear()
        self._poller.reset()
        self._clear_output()
        self._requeue_graph_leds()
        self._graph_invalidate()

    def set_graph_listener(self, listener: Callable[..., None] | None) -> None:
        """Who receives executor states for ``input.executor`` nodes (``executor_update``)."""

        self._graph_listener = listener

    def set_graph_targets(self, targets: set[tuple[int | str, int]]) -> None:
        """Executors the graph reads; they are polled even with LED feedback off."""

        targets = set(targets)
        if targets == self._graph_targets:
            return
        self._graph_targets = targets
        ranges: dict[tuple[int | str, int], list[int]] = {}
        for page, executor in targets:
            ranges.setdefault(_block_key(page, executor), []).append(executor)
        self._poller.set_graph_blocks(blocks_from_ranges(ranges))

    def _graph_invalidate(self) -> None:
        """The console is gone: every graph input reports ``valid = false``."""

        if self._graph_listener is None:
            return
        for page, executor in sorted(self._graph_targets, key=str):
            self._graph_listener(
                page, executor, running=False, fader=0.0, color=0.0, valid=False
            )

    def _apply_graph(self, snapshot: PlaybackSnapshot, block: RequestBlock) -> None:
        if self._graph_listener is None:
            return
        for page, executor in sorted(self._graph_targets, key=str):
            if page != block.page or executor not in range(
                block.start + 1, block.start + block.count + 1
            ):
                continue
            if snapshot.page != response_page(page):
                continue
            state = snapshot.executors.get(executor)
            if state is None and snapshot.lead_of(executor) is not None:
                state = snapshot.executors.get(snapshot.lead_of(executor))
            if state is None and executor not in snapshot.seen_executors:
                continue
            running = bool(state.running) if state is not None else False
            color = float(state.color) if state is not None and state.color is not None else 0.0
            self._graph_listener(
                page, executor, running=running, fader=0.0, color=color, valid=True
            )

    def _clear_output(self, *, clear_stalled: bool = False) -> None:
        self._outbox.clear()
        self._next_send.clear()
        self._unconsumed_since.clear()
        self._pending_after_send.clear()
        self._preambled.clear()
        self._overlays.clear()
        if clear_stalled:
            self._stalled.clear()

    def resend_device(self, device: str) -> None:
        """Send the full LED state of one device again on the next poll."""

        self._reset_device(device)

    def _reset_device(self, device: str) -> None:
        for key in [k for k in self._last if k[0] == device]:
            self._last.pop(key, None)
        self._outbox.pop(device, None)
        self._overlays.pop(device, None)
        self._next_send.pop(device, None)
        self._unconsumed_since.pop(device, None)
        self._pending_after_send.pop(device, None)
        self._preambled.discard(device)
        self._stalled.discard(device)
        self._requeue_graph_leds(device)

    # -- LEDs driven by signal graphs -----------------------------------------

    def _graph_state(self, device: str, color: int, level: int) -> LedState | None:
        encoder = self._encoders.get(device)
        if encoder is None:
            return None
        if isinstance(encoder, AslEncoder):
            return (level, color)
        index = max(0, min(len(PALETTE) - 1, color))
        if level <= 0:
            return MODE_BASE["off"]
        return MODE_BASE["dark" if level < 64 else "bright"] + index

    def set_graph_led(self, device: str, note: int, color: int, level: int) -> None:
        """Show ``(colour, level)`` on one LED; the protocol of the device encodes it.

        A level above 0 owns the note: executor feedback keeps its wish in
        ``_desired`` but does not send. A level of 0 or below releases the
        note and that wish (or off, when none is stored) is sent at once.
        """

        if level <= 0:
            self._graph_leds.pop((device, note), None)
            self._restore_graph_led(device, note)
            return
        self._graph_leds[(device, note)] = (color, level)
        self._push_graph_led(device, note)

    def _restore_graph_led(self, device: str, note: int) -> None:
        """Send the stored executor or dark wish after a graph LED lets go."""

        encoder = self._encoders.get(device, _MIDICRAFT)
        state = self._desired.get(self._led_cache_key(device, 1, note), encoder.off())
        self._send_led(device, 1, note, state, "Graph-Ende")

    def _push_graph_led(self, device: str, note: int) -> None:
        color, level = self._graph_leds[(device, note)]
        state = self._graph_state(device, color, level)
        if state is None:
            LOGGER.debug("Graph-LED %s Note %d: Gerät ohne LED-Protokoll", device, note)
            return
        if self._last.get((device, note)) == state:
            waiting = self._outbox.get(device)
            if waiting is not None and waiting.get(note, state) != state:
                del waiting[note]
            return
        if self._dry_run:
            self._last[(device, note)] = state
            return
        self._queue_change(device, _outbox_key(1, note), state)

    def _requeue_graph_leds(self, device: str | None = None) -> None:
        for dev, note in list(self._graph_leds):
            if device is None or dev == device:
                self._push_graph_led(dev, note)

    def forget_graph_leds(self) -> None:
        """A new graph generation starts: drop what the old one wanted shown."""

        self._graph_leds.clear()

    @property
    def targets(self) -> tuple[LedTarget, ...]:
        return tuple(self._targets)

    async def run(self) -> None:
        """Poll until cancelled, following later config reloads."""

        pump = asyncio.create_task(self._pump_loop(), name="ma2pi-feedback-pump")
        active = False
        try:
            while True:
                enabled = self.config.feedback.enabled and bool(self._targets)
                if enabled != active:
                    active = enabled
                    if active:
                        LOGGER.info(
                            "Executor-Feedback aktiv: %d LEDs, %d Abfrageblöcke, %.0f ms",
                            len(self._targets),
                            len(self._blocks),
                            self.config.feedback.interval_ms,
                        )
                    elif not self.config.feedback.enabled:
                        LOGGER.info("Executor-Feedback ist deaktiviert")
                    else:
                        LOGGER.info(
                            "Executor-Feedback aktiv, aber kein LED-fähiges Button-Ziel"
                        )
                try:
                    self._sync_devices()
                    await self.step()
                except asyncio.CancelledError:
                    raise
                except Exception:  # pragma: no cover - defensive
                    LOGGER.exception("Executor-Feedback-Zyklus fehlgeschlagen")
                await self._wait_cycle()
        finally:
            pump.cancel()
            try:
                await pump
            except asyncio.CancelledError:
                pass

    async def _pump_loop(self) -> None:
        """Send queued LED frames at each device's own pace."""

        while True:
            try:
                delay = self.pump()
            except Exception:  # pragma: no cover - defensive
                LOGGER.exception("LED-Ausgabe fehlgeschlagen")
                delay = _RETRY_SECONDS
            if delay is None:
                self._wake.clear()
                await self._wake.wait()
            else:
                await self._sleep(delay)

    def _led_cache_key(
        self, device: str, channel: int, note: int
    ) -> tuple[str, int] | tuple[str, int, int]:
        return (device, note) if channel == 1 else (device, channel, note)

    def pump(self) -> float | None:
        """Send every frame that is due and return the wait for the next one."""

        now = self._clock()
        wait: float | None = None
        probe = getattr(self._midi, "output_pending", None)
        for device in list(self._outbox):
            outbox = self._outbox.get(device)
            if not outbox or device in self._stalled:
                continue
            due = self._next_send.get(device, 0.0)
            if now < due:
                wait = due - now if wait is None else min(wait, due - now)
                continue
            if self._output_stalled(device, now):
                continue
            raw_key, state = next(iter(outbox.items()))
            channel, note = _unpack_outbox_key(raw_key)
            encoder = self._encoders.get(device, _MIDICRAFT)
            payload = encoder.frame(channel, note, state)
            if encoder.preamble and device not in self._preambled:
                payload = encoder.preamble + payload
            interval = self._intervals.get(device, _DEFAULT_FRAME_INTERVAL)
            if self._midi.send(device, payload):
                del outbox[raw_key]
                self._preambled.add(device)
                self._last[self._led_cache_key(device, channel, note)] = state
                if probe is not None:
                    after = probe(device)
                    if after is not None and after > 0:
                        self._pending_after_send[device] = after
                    else:
                        self._pending_after_send.pop(device, None)
            else:
                LOGGER.debug("LED-Frame für %s Note %d nicht gesendet", device, note)
                interval = max(interval, _RETRY_SECONDS)
            self._next_send[device] = now + interval
            if self._outbox.get(device):
                wait = interval if wait is None else min(wait, interval)
        return wait

    def _output_stalled(self, device: str, now: float) -> bool:
        """Pause a device whose written bytes make zero drain progress for 2 s."""

        probe = getattr(self._midi, "output_pending", None)
        pending = probe(device) if probe is not None else None
        if not pending:
            self._unconsumed_since.pop(device, None)
            self._pending_after_send.pop(device, None)
            return False
        prev_after = self._pending_after_send.get(device)
        if prev_after is not None and pending < prev_after:
            # At least (prev_after - pending) bytes were consumed since the
            # previous write, so output is actively draining.
            self._unconsumed_since[device] = now
            self._pending_after_send[device] = pending
            return False
        since = self._unconsumed_since.setdefault(device, now)
        if now - since < OUTPUT_STALL_SECONDS:
            return False
        self._stalled.add(device)
        LOGGER.warning(
            "MIDI-Ausgabe an %s gestaut (%d Bytes seit %.0f s nicht abgenommen); "
            "LED-Ausgabe für dieses Gerät pausiert bis zum erneuten Öffnen",
            device,
            pending,
            now - since,
        )
        return True

    async def step(self) -> None:
        """Run one poll cycle: request open blocks and apply answers.

        The poller also serves the executor topology, so a cycle can run with
        LED feedback off; the LED-only parts then stay idle.
        """

        if not getattr(self._client, "authenticated", False):
            return
        led_active = self.config.feedback.enabled and bool(self._targets or self._dark)
        if led_active:
            self._sync_devices()
            self._expire_overlays()
            self._queue_dark()
        await self._poller.step()
        if led_active:
            self.pump()

    def _queue_change(
        self, device: str, key: int | tuple[int, int], state: LedState
    ) -> None:
        """Queue a change of one LED."""

        self._outbox.setdefault(device, {})[key] = state
        self._wake.set()

    def _set_led(
        self, device: str, channel: int, note: int, state: LedState, *, label: str = ""
    ) -> None:
        """Want ``state`` on one LED; it is sent when it differs from what is lit.

        The wish is kept in ``_desired``, so the LED returns to it when a bank
        indicator or a graph LED ends.  While an indicator or a graph LED
        (level above 0) holds the LED nothing is sent.
        """

        led = self._led_cache_key(device, channel, note)
        self._desired[led] = state
        overlay = self._overlays.get(device)
        if overlay is not None and (channel, note) in overlay.keys:
            return
        if channel == 1 and (device, note) in self._graph_leds:
            return
        self._send_led(device, channel, note, state, label)

    def _send_led(
        self, device: str, channel: int, note: int, state: LedState, label: str = ""
    ) -> None:
        led = self._led_cache_key(device, channel, note)
        out_key = _outbox_key(channel, note)
        waiting = self._outbox.get(device)
        if self._last.get(led) == state:
            # A pending change with another state is stale: the LED went back
            # before it was sent.
            if waiting is not None and waiting.get(out_key, state) != state:
                del waiting[out_key]
            return
        if self._dry_run:
            encoder = self._encoders.get(device, _MIDICRAFT)
            LOGGER.info(
                "dry-run: LED %s Note %d Frame %s",
                label or "-",
                note,
                encoder.frame(channel, note, state).hex(" "),
            )
            self._last[led] = state
            return
        self._queue_change(device, out_key, state)

    async def _wait_cycle(self) -> None:
        """Sleep until the next poll is due, an indicator ends or a bank changes."""

        delay = self._poller.interval()
        if self._overlays:
            now = self._clock()
            timed = [o.until for o in self._overlays.values() if o.until is not None]
            soonest = min(timed) if timed else now + delay
            delay = max(0.01, min(delay, soonest - now))
        if self._poll_now.is_set():
            self._poll_now.clear()
            return
        sleeper = asyncio.ensure_future(self._sleep(delay))
        waker = asyncio.ensure_future(self._poll_now.wait())
        try:
            await asyncio.wait({sleeper, waker}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in (sleeper, waker):
                task.cancel()
            await asyncio.gather(sleeper, waker, return_exceptions=True)
        self._poll_now.clear()

    def _queue_dark(self) -> None:
        """Queue the off state for LEDs without a target that is not shown yet."""

        for led in self._dark:
            if led.device not in self._devices:
                continue
            if led.channel == 1 and (led.device, led.note) in self._graph_leds:
                continue  # a signal graph shows this LED: do not switch it off
            encoder = self._encoders.get(led.device, _MIDICRAFT)
            state = encoder.off()
            self._set_led(led.device, led.channel, led.note, state, label="ohne Ziel")

    def _sync_devices(self) -> None:
        paths = getattr(self._midi, "open_devices", {}) or {}
        gens = getattr(self._midi, "open_generations", None) or {}
        current = {
            name: (path, int(gens.get(name, 1))) for name, path in paths.items()
        }
        if current == self._devices:
            return
        changed = {
            name
            for name in (set(current) | set(self._devices))
            if current.get(name) != self._devices.get(name)
        }
        self._devices = current
        for name in changed:
            self._reset_device(name)

    def _apply(self, snapshot: PlaybackSnapshot, block: RequestBlock) -> None:
        feedback = self.config.feedback
        fallback = palette_index(feedback.fallback_color)
        empty_page = not snapshot.executors and bool(snapshot.seen_executors)
        mirror = self.config.mapping.combined_executors != "off"
        for target in self._targets:
            if snapshot.page != response_page(target.page):
                continue
            encoder = self._encoders.get(target.device, _MIDICRAFT)
            executor = snapshot.executors.get(target.executor)
            if executor is None and mirror:
                lead = snapshot.lead_of(target.executor)
                if lead is not None:
                    executor = snapshot.executors.get(lead)
            if executor is not None:
                state = encoder.state(
                    executor.running, executor.color, feedback.off_state, fallback
                )
            elif target.executor in snapshot.empty_executors or (
                empty_page and target.executor in snapshot.seen_executors
            ):
                state = encoder.off()
            else:
                continue
            self._set_led(
                target.device, target.channel, target.note, state, label=target.control
            )
