"""``ExecutorFeedback``: polling clock, output queue and LED sending."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import TYPE_CHECKING, Any, Awaitable, Callable

from ..palette import PALETTE
from .encoders import MODE_BASE, AslEncoder, LedEncoder, LedState, _MIDICRAFT, encoder_for, palette_index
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


def _refresh_intervals(config: "AppConfig") -> dict[str, float]:
    """Seconds for a full LED refresh, per device that has one configured."""

    result: dict[str, float] = {}
    for name, device in config.devices.items():
        if device.backend != "midi":
            continue
        feedback = config.profiles[device.profile].led_feedback
        if feedback is not None and feedback.enabled and feedback.refresh_interval_ms:
            result[name] = feedback.refresh_interval_ms / 1000.0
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


class ExecutorFeedback:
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
            clock=clock,
            timeout=timeout,
        )
        self._targets: list[LedTarget] = []
        self._dark: list[DarkLed] = []
        self._blocks: dict[tuple[int | str, int], RequestBlock] = {}
        self._last: dict[tuple[str, int] | tuple[str, int, int], LedState] = {}
        self._devices: dict[str, tuple[str, int]] = {}
        self._outbox: dict[str, dict[int | tuple[int, int], LedState]] = {}
        # Refresh frames only leave while a device's ``_outbox`` is empty, so a
        # real change never waits behind a refresh round.
        self._refresh_out: dict[str, dict[int | tuple[int, int], LedState]] = {}
        self._next_send: dict[str, float] = {}
        self._intervals: dict[str, float] = {}
        self._encoders: dict[str, LedEncoder] = {}
        self._preambled: set[str] = set()
        self._unconsumed_since: dict[str, float] = {}
        self._pending_after_send: dict[str, int] = {}
        self._stalled: set[str] = set()
        self._refresh_due: dict[str, float] = {}
        self._refresh_turn: dict[str, int] = {}
        #: LEDs graph nodes drive: ``(device, note) -> (colour, level)``; re-sent after any reset.
        self._graph_leds: dict[tuple[str, int], tuple[int, int]] = {}
        #: ``(page, executor)`` the graph reads, and who is told about them.
        self._graph_targets: set[tuple[int | str, int]] = set()
        self._graph_listener: Callable[..., None] | None = None
        self._wake = asyncio.Event()
        self.set_config(config)

    def set_config(self, config: "AppConfig") -> None:
        """Adopt a new configuration and drop all cached LED states."""

        self.config = config
        self._targets, self._blocks = build_feedback_targets(config)
        self._dark = build_dark_leds(config, self._targets)
        self._intervals = _frame_intervals(config)
        self._refresh = _refresh_intervals(config)
        self._encoders = _encoders(config)
        self._last.clear()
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
        self._refresh_out.clear()
        self._next_send.clear()
        self._unconsumed_since.clear()
        self._pending_after_send.clear()
        self._preambled.clear()
        self._refresh_due.clear()
        self._refresh_turn.clear()
        if clear_stalled:
            self._stalled.clear()

    def resend_device(self, device: str) -> None:
        """Send the full LED state of one device again on the next poll."""

        self._reset_device(device)

    def _reset_device(self, device: str) -> None:
        for key in [k for k in self._last if k[0] == device]:
            self._last.pop(key, None)
        self._outbox.pop(device, None)
        self._refresh_out.pop(device, None)
        self._next_send.pop(device, None)
        self._unconsumed_since.pop(device, None)
        self._pending_after_send.pop(device, None)
        self._preambled.discard(device)
        self._stalled.discard(device)
        self._refresh_due.pop(device, None)
        self._refresh_turn.pop(device, None)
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
        """Show ``(colour, level)`` on one LED; the protocol of the device encodes it."""

        self._graph_leds[(device, note)] = (color, level)
        self._push_graph_led(device, note)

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
                await self._sleep(self._poller.interval())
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
        for device in dict.fromkeys([*self._outbox, *self._refresh_out]):
            outbox = self._outbox.get(device) or self._refresh_out.get(device)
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
            if self._outbox.get(device) or self._refresh_out.get(device):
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
            self._queue_dark()
            self._queue_refresh()
        await self._poller.step()
        if led_active:
            self.pump()

    def _queue_refresh(self) -> None:
        """Re-send the LEDs of one bank channel at a time to devices that need it.

        A device that drops LED notes of banks it does not show, and does not
        announce a bank switch, would stay on its default colours after a switch
        until the executor changes.  Resending every channel within the refresh
        interval bounds that delay.  Channels take turns so a refresh never
        floods the output; a new round waits until the previous one has left.
        """

        if self._dry_run:
            return
        now = self._clock()
        for device, interval in self._refresh.items():
            if device not in self._devices or device in self._stalled:
                continue
            if self._refresh_out.get(device) or now < self._refresh_due.get(device, 0.0):
                continue
            by_channel: dict[int, list[tuple[int, LedState]]] = {}
            for key, state in self._last.items():
                if key[0] != device:
                    continue
                channel, note = (1, key[1]) if len(key) == 2 else (key[1], key[2])
                by_channel.setdefault(channel, []).append((note, state))
            if not by_channel:
                continue
            channels = sorted(by_channel)
            turn = self._refresh_turn.get(device, 0) % len(channels)
            channel = channels[turn]
            self._refresh_turn[device] = turn + 1
            self._refresh_due[device] = now + interval / len(channels)
            pending = self._outbox.get(device, {})
            refresh = self._refresh_out.setdefault(device, {})
            for note, state in sorted(by_channel[channel], key=lambda item: item[0]):
                key = _outbox_key(channel, note)
                if key not in pending:
                    refresh[key] = state
            self._wake.set()

    def _queue_change(
        self, device: str, key: int | tuple[int, int], state: LedState
    ) -> None:
        """Queue a real change; it replaces a waiting refresh of the same LED."""

        self._outbox.setdefault(device, {})[key] = state
        refresh = self._refresh_out.get(device)
        if refresh is not None:
            refresh.pop(key, None)
        self._wake.set()

    def _queue_dark(self) -> None:
        """Queue the off state for LEDs without a target that is not shown yet."""

        for led in self._dark:
            if led.device not in self._devices:
                continue
            encoder = self._encoders.get(led.device, _MIDICRAFT)
            state = encoder.off()
            key = self._led_cache_key(led.device, led.channel, led.note)
            if self._last.get(key) == state:
                continue
            if self._dry_run:
                LOGGER.info(
                    "dry-run: LED ohne Ziel %s Note %d Frame %s",
                    led.device,
                    led.note,
                    encoder.frame(led.channel, led.note, state).hex(" "),
                )
                self._last[key] = state
                continue
            self._queue_change(led.device, _outbox_key(led.channel, led.note), state)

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
            led = self._led_cache_key(target.device, target.channel, target.note)
            out_key = _outbox_key(target.channel, target.note)
            waiting = self._outbox.get(target.device)
            if self._last.get(led) == state:
                # A pending change with another state is stale: the executor
                # went back before it was sent.  A queued refresh of this LED
                # carries this very state and stays queued.
                if waiting is not None and waiting.get(out_key, state) != state:
                    del waiting[out_key]
                continue
            if self._dry_run:
                LOGGER.info(
                    "dry-run: LED %s Note %d Frame %s",
                    target.control,
                    target.note,
                    encoder.frame(target.channel, target.note, state).hex(" "),
                )
                self._last[led] = state
                continue
            self._queue_change(target.device, out_key, state)
