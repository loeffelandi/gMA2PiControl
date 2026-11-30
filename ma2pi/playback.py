"""Route normalised inputs to executor playbacks before the mapping engine."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, replace
from typing import Callable

from .acceleration import ValueAccelerator
from .events import InputEvent
from .mapping import MappingEngine
from .config import effective_transport
from .playback_targets import PlaybackTarget, resolve_target
from .topology import FLOATING_START, ExecutorTopology

LOGGER = logging.getLogger("ma2pi.playback")

#: Encoder steps kept per fader while its value is still unknown.
WAITING_MOVES_MAX = 256
#: Drop a wait the console has not answered, so requests do not continue forever.
WAITING_TIMEOUT_S = 30.0


@dataclass
class _Wait:
    """Movement collected while the Web Remote fader of a bank is still unknown."""

    anchor: float | None
    moves: list[tuple[float, float]]
    target: PlaybackTarget
    started: float


class PlaybackRouter:
    """Consume events that have a ``[mapping.playbacks]`` target.

    The router runs before the mapping engine: a control with a playback target
    must not additionally trigger a hardkey or command.  Pressed buttons bind
    their resolved target per ``(device, control)`` so releases always hit the
    pressed executor even across bank changes or ``DeviceLost``.
    """

    def __init__(
        self,
        engine: MappingEngine,
        client,
        *,
        clock: Callable[[], float] = time.monotonic,
        topology: ExecutorTopology | None = None,
        midi=None,
    ) -> None:
        self._engine = engine
        self._client = client
        self._clock = clock
        self._topology = topology
        self._midi = midi
        self._midi_warned: set[tuple[int | str, int, int]] = set()
        #: Presses that left over the Web Remote because the MIDI remote was not synced yet.
        self._midi_web: set[tuple[int | str, int, int]] = set()
        self._last_value: dict[tuple[str, int | str, int], float] = {}
        self._pressed: dict[tuple[str, str], PlaybackTarget] = {}
        self._warned: set[tuple[str, str]] = set()
        self._last_bank: dict[str, int] = {}
        #: Executor buttons held for graph nodes, by owner.
        self._graph_pressed: dict[str, PlaybackTarget] = {}
        self._accelerator = ValueAccelerator(engine.config.mapping.value_acceleration)
        self._config_id = id(engine.config)
        #: Last raw position of an absolute encoder, independent of the bank.
        self._physical: dict[tuple[str, str], float] = {}
        #: Bank of the last value event, so a direct ``handle`` can see a switch.
        self._event_bank: dict[tuple[str, str], int] = {}
        #: ``(response page, executor)`` -> ``fader.v`` from the Web Remote.
        self._reported: dict[tuple[int, int], float] = {}
        self._waiting: dict[tuple[str, int, str], _Wait] = {}
        #: Encoders whose unanswered wait expired. They stay silent until a
        #: console value arrives or a bank change adopts the target again.
        self._quiet: set[tuple[str, int, str]] = set()
        self._swallow: set[str] = set()
        self._input_depth = 0
        self._fader_requests: set[tuple[int | str, int]] = set()
        self._want_fader: Callable[[int | str, int], None] | None = None

    def _resolve(self, event: InputEvent) -> PlaybackTarget | None:
        return resolve_target(self._engine.config, event.device, event.bank, event.control)

    def _combined_enabled(self) -> bool:
        mapping = self._engine.config.mapping
        return getattr(mapping, "combined_executors", "auto") != "off"

    def _follow_lead(self, target: PlaybackTarget) -> PlaybackTarget:
        """Send a press on a covered Floating slot to the leading executor.

        The Floating tile of a wide executor has a single button and the MA has
        no executor for the covered slot, so the Web Remote sends the leading
        ``execIndex`` with ``buttonId 0``.  The fader view is left alone: every
        slot of a wide fader executor keeps its own executor, buttons and fader.
        """

        if (
            self._topology is None
            or target.kind != "button"
            or target.executor < FLOATING_START
            or not self._combined_enabled()
        ):
            return target
        resolution = self._topology.resolve(target.page, target.executor)
        if not resolution.covered:
            return target
        LOGGER.debug(
            "Executor %d auf Page %s ist von %d überdeckt; Taste geht an %d",
            target.executor,
            target.page,
            resolution.executor,
            resolution.executor,
        )
        return replace(target, executor=resolution.executor, button=1)

    def _client_live(self) -> bool:
        return bool(
            getattr(self._client, "connected", True)
            or getattr(self._client, "dry_run", False)
        )

    def bank_changed(self, change) -> None:
        """A software bank switch: send the new bank's MA page right away."""

        if not change.active_changed:
            return
        settings = self._engine.config.mapping.device_banks.get(change.device)
        layer = settings.banks.get(change.active) if settings is not None else None
        if layer is not None and layer.ma_page is not None:
            if self._last_bank.get(change.device) != change.active:
                if hasattr(self._client, "command"):
                    self._client.command(f"Page {layer.ma_page}")
        if self._client_live():
            self._last_bank[change.device] = change.active
        self._take_over(change.device, change.active)
        if self._input_depth:
            self._swallow.add(change.device)

    def begin_input(self) -> None:
        """Mark the span from ``Banks.retag`` to ``handle`` of one input event."""

        self._input_depth += 1

    def end_input(self) -> None:
        if self._input_depth:
            self._input_depth -= 1
        if self._input_depth == 0:
            self._swallow.clear()

    def bind_fader_request(self, want: Callable[[int | str, int], None]) -> None:
        """Ask ``want`` for a missing fader block instead of the client directly."""

        self._want_fader = want

    def note_snapshot(self, snapshot) -> None:
        """Remember ``fader.v`` from a playbacks answer and release encoders waiting on it.

        An answer that still lacks a waited executor clears the request token.
        The block is asked again, unless the console listed that executor and
        simply sent no fader level. The next turn asks in that case.
        """

        page = getattr(snapshot, "page", None)
        faders = getattr(snapshot, "faders", None) or {}
        seen = getattr(snapshot, "seen_executors", ()) or ()
        if not isinstance(page, int) or (not faders and not seen):
            return
        for executor, value in faders.items():
            self._reported[(page, int(executor))] = max(0.0, min(1.0, float(value)))
        self._release_waiting(page)
        present = {int(executor) for executor in faders}
        seen_ids = {int(executor) for executor in seen}
        for key, waiting in list(self._waiting.items()):
            if self._page_key(waiting.target.page) != page:
                continue
            if self._wait_expired(waiting):
                self._waiting.pop(key, None)
                self._quiet.add(key)
                continue
            executor = waiting.target.executor
            if executor in present:
                continue
            start = ((executor - 1) // 5) * 5
            self._fader_requests.discard((waiting.target.page, start))
            if executor in seen_ids:
                continue
            self._request_fader(waiting.target)

    def _maybe_page(self, event: InputEvent) -> None:
        if event.kind == "key" and event.value < 0.5:
            return
        settings = self._engine.config.mapping.device_banks.get(event.device)
        layer = settings.banks.get(event.bank) if settings is not None else None
        if layer is not None and layer.ma_page is not None:
            if self._last_bank.get(event.device) != event.bank:
                if hasattr(self._client, "command"):
                    self._client.command(f"Page {layer.ma_page}")
        if self._client_live():
            self._last_bank[event.device] = event.bank

    def _remote_address(self, key: tuple[int | str, int, int]):
        """The MIDI address of ``key``, or ``None`` when this remote has none."""

        midi = self._midi
        if midi is None:
            return None
        finder = getattr(midi, "address", None)
        if not callable(finder):
            return None
        return finder(key)

    def _send_button(self, target: PlaybackTarget, pressed: bool) -> None:
        if target.transport != "midi":
            self._client.playback_button(target.page, target.executor, target.button, pressed)
            return
        key = (target.page, target.executor, target.button)
        # The press went out over the Web Remote while sync was catching up;
        # the release has to take the same path even if the table has caught up.
        if not pressed and key in self._midi_web:
            self._midi_web.discard(key)
            self._client.playback_button(target.page, target.executor, target.button, pressed)
            return
        if self._midi is not None and self._midi.press(key, pressed):
            self._midi_warned.discard(key)
            self._midi_web.discard(key)
            return
        if (
            pressed
            and self._midi is not None
            and self._midi.connected
            and not self._midi.is_synced(key)
            and self._remote_address(key) is not None
        ):
            self._midi_web.add(key)
            self._midi_warned.discard(key)
            self._client.playback_button(target.page, target.executor, target.button, pressed)
            return
        if key in self._midi_warned:
            return
        self._midi_warned.add(key)
        if self._midi is None:
            reason = "MIDI-Remote-Ausgang nicht aktiv"
        elif not self._midi.connected:
            reason = "RTP-MIDI-Sitzung getrennt"
        else:
            reason = "MIDI-Remote in der MA nicht abgeglichen"
        LOGGER.warning(
            "Executor %s.%d Button %d verworfen: %s",
            target.page,
            target.executor,
            target.button,
            reason,
        )

    # -- signal graph --------------------------------------------------------

    def graph_button(
        self,
        owner: str,
        page: int | str,
        executor: int,
        button: int,
        transport: str,
        pressed: bool,
        *,
        send: bool = True,
    ) -> None:
        """Press or release an executor button for a graph node (same transport choice as the mapping)."""

        if pressed:
            if owner in self._graph_pressed:
                return
            if transport == "auto":
                transport = effective_transport("button", None, self._engine.config.midi_remote.enabled)
            target = PlaybackTarget(page, executor, "button", button, False, transport)
            target = self._follow_lead(target) if transport != "midi" else target
            self._graph_pressed[owner] = target
            self._send_button(target, True)
            return
        bound = self._graph_pressed.pop(owner, None)
        if bound is not None and (send or bound.transport == "midi"):
            self._send_button(bound, False)

    def graph_fader(self, page: int | str, executor: int, value: float) -> None:
        self._client.playback_fader(page, executor, max(0.0, min(1.0, float(value))))

    def release_owners(self, prefix: str, *, send: bool = True) -> None:
        for owner in [o for o in reversed(self._graph_pressed) if o.startswith(prefix)]:
            self.graph_button(owner, 0, 0, 0, "web", False, send=send)

    def release_device(self, device: str, *, send: bool = True) -> None:
        """Release any held playback buttons belonging to ``device``."""

        keys = [key for key in self._pressed if key[0] == device]
        for key in reversed(keys):
            target = self._pressed.pop(key)
            if send or target.transport == "midi":
                self._send_button(target, False)

    def cleanup(self, *, send: bool = True) -> None:
        """Release all held playback buttons (e.g. on config swap or shutdown)."""

        for key in reversed(list(self._pressed)):
            target = self._pressed.pop(key)
            if send or target.transport == "midi":
                self._send_button(target, False)
        self._pressed.clear()
        self.release_owners("", send=send)

    def on_connection_lost(self) -> None:
        """Reset cached page, fader and button state after session loss.

        Buttons held over MIDI stay bound: their release does not depend on
        the Web Remote session and must still reach the MA.
        """

        self._pressed = {
            key: target
            for key, target in self._pressed.items()
            if target.transport == "midi"
        }
        self._graph_pressed = {
            owner: target
            for owner, target in self._graph_pressed.items()
            if target.transport == "midi"
        }
        self._last_bank.clear()
        self._last_value.clear()
        self._fader_requests.clear()
        self._waiting.clear()
        self._quiet.clear()
        self._reported.clear()

    def handle(self, event: InputEvent) -> bool:
        if getattr(self._engine, "frozen", False):
            return True
        config = self._engine.config
        if id(config) != self._config_id:
            self._last_value.clear()
            self._warned.clear()
            self._last_bank.clear()
            self._accelerator = ValueAccelerator(config.mapping.value_acceleration)
            self._physical.clear()
            self._event_bank.clear()
            self._reported.clear()
            self._waiting.clear()
            self._quiet.clear()
            self._swallow.clear()
            self._fader_requests.clear()
            self._config_id = id(config)

        triggering = False
        if event.device in self._swallow:
            self._swallow.discard(event.device)
            triggering = event.kind == "value"

        if event.kind == "key":
            press_key = (event.device, event.control)
            if event.value < 0.5:
                bound = self._pressed.pop(press_key, None)
                if bound is not None:
                    self._send_button(bound, False)
                    return True
                is_held = getattr(self._engine, "is_held", None)
                if is_held is not None and is_held(event.device, event.control):
                    return False
                settings = config.mapping.device_banks.get(event.device)
                layer = settings.banks.get(event.bank) if settings is not None else None
                if layer is not None and event.control in layer.keys:
                    return False
                target = self._resolve(event)
                if target is None:
                    return False
                if target.kind == "button":
                    LOGGER.debug(
                        "Playback-Release ohne Press verworfen: %s (%s)",
                        event.control,
                        event.device,
                    )
                    return True
                self._warn_mismatch(event, target)
                return True

            settings = config.mapping.device_banks.get(event.device)
            layer = settings.banks.get(event.bank) if settings is not None else None
            if layer is not None and event.control in layer.keys:
                return False

        self._maybe_page(event)
        target = self._resolve(event)
        if target is None:
            return False

        if target.kind == "button":
            if event.kind != "key":
                self._warn_mismatch(event, target)
                return True
            pressed = event.value >= 0.5
            if pressed:
                # A MIDI remote on a covered slot already acts like the console
                # key of that column; only the Web Remote needs the lead.
                if target.transport != "midi":
                    target = self._follow_lead(target)
                self._pressed[(event.device, event.control)] = target
            self._send_button(target, pressed)
            return True

        if event.kind != "value":
            self._warn_mismatch(event, target)
            return True

        kind = self._control_kind(event.device, event.control)
        if kind == "encoder":
            return self._handle_encoder(event, target, triggering)
        if kind in {"fader", "poti"} or not target.accelerated:
            value = float(event.value)
        else:
            value = self._accelerator.apply(
                (event.device, event.bank, event.control),
                float(event.value),
                self._clock(),
            )
            LOGGER.debug(
                "Wert-Beschleunigung %s (Gerät=%s, Bank=%d): roh=%.5f virtuell=%.5f",
                event.control,
                event.device,
                event.bank,
                float(event.value),
                value,
            )
        return self._emit_fader(event.control, target, value)

    def _handle_encoder(self, event: InputEvent, target: PlaybackTarget, triggering: bool) -> bool:
        raw = max(0.0, min(1.0, float(event.value)))
        physical = (event.device, event.control)
        self._physical[physical] = raw
        key = (event.device, event.bank, event.control)
        previous = self._event_bank.get(physical)
        if previous is not None and previous != event.bank:
            triggering = True
        self._event_bank[physical] = event.bank
        if triggering:
            self._adopt(key, raw, target)
            return True
        waiting = self._waiting.get(key)
        if waiting is not None:
            if self._wait_expired(waiting):
                self._waiting.pop(key, None)
                self._quiet.add(key)
            else:
                if waiting.anchor is None:
                    waiting.anchor = raw
                else:
                    self._remember_move(waiting, raw)
                self._request_fader(waiting.target)
                return True
        if key in self._quiet:
            reported = self._reported_for(target)
            if reported is None:
                return True
            self._quiet.discard(key)
            if not self._accelerator.has_baseline(key):
                self._accelerator.seed(key, raw, reported)
                return True
        if self._accelerator.needs_anchor(key):
            self._accelerator.anchor(key, raw)
            return True
        value = self._accelerator.apply(
            key, raw, self._clock(), accelerate=target.accelerated
        )
        if target.accelerated:
            LOGGER.debug(
                "Wert-Beschleunigung %s (Gerät=%s, Bank=%d): roh=%.5f virtuell=%.5f",
                event.control,
                event.device,
                event.bank,
                raw,
                value,
            )
        return self._emit_fader(event.control, target, value)

    def _emit_fader(self, control: str, target: PlaybackTarget, value: float) -> bool:
        value = max(0.0, min(1.0, value))
        key = (control, target.page, target.executor)
        if self._last_value.get(key) == value:
            return True
        if self._client_live():
            self._last_value[key] = value
        self._client.playback_fader(target.page, target.executor, value)
        return True

    def _take_over(self, device: str, bank: int) -> None:
        for control in self._encoder_names(device):
            self._event_bank[(device, control)] = bank
            target = resolve_target(self._engine.config, device, bank, control)
            if target is None or target.kind != "fader":
                continue
            self._adopt((device, bank, control), self._physical.get((device, control)), target)

    def _adopt(self, key: tuple[str, int, str], raw: float | None, target: PlaybackTarget) -> None:
        self._quiet.discard(key)
        reported = self._reported_for(target)
        if reported is None:
            self._waiting[key] = _Wait(raw, [], target, self._clock())
            self._request_fader(target)
            return
        self._waiting.pop(key, None)
        self._accelerator.seed(key, raw, reported)

    def _release_waiting(self, page: int) -> None:
        for key, waiting in list(self._waiting.items()):
            if self._page_key(waiting.target.page) != page:
                continue
            reported = self._reported.get((page, waiting.target.executor))
            if reported is None:
                continue
            self._accelerator.seed(key, waiting.anchor, reported)
            value = reported
            for raw, now in waiting.moves:
                value = self._accelerator.apply(
                    key, raw, now, accelerate=waiting.target.accelerated
                )
            del self._waiting[key]
            start = ((waiting.target.executor - 1) // 5) * 5
            self._fader_requests.discard((waiting.target.page, start))
            if waiting.moves:
                self._emit_fader(key[2], waiting.target, value)

    def _remember_move(self, waiting: _Wait, raw: float) -> None:
        waiting.moves.append((raw, self._clock()))
        extra = len(waiting.moves) - WAITING_MOVES_MAX
        if extra > 0:
            del waiting.moves[:extra]

    def _wait_expired(self, waiting: _Wait) -> bool:
        return self._clock() - waiting.started > WAITING_TIMEOUT_S

    def _request_fader(self, target: PlaybackTarget) -> None:
        start = ((target.executor - 1) // 5) * 5
        token = (target.page, start)
        if token in self._fader_requests:
            return
        self._fader_requests.add(token)
        if self._want_fader is not None:
            self._want_fader(target.page, target.executor)
            return
        request = getattr(self._client, "request_playbacks", None)
        if request is None:
            return
        items_type = 3 if target.executor >= 101 else 2
        request(target.page, start, 5, items_type, items_type)

    def _reported_for(self, target: PlaybackTarget) -> float | None:
        return self._reported.get((self._page_key(target.page), target.executor))

    @staticmethod
    def _page_key(page: int | str) -> int:
        return 0 if page == "current" else int(page)

    def _control_kind(self, device: str, control: str) -> str:
        config = self._engine.config
        entry = config.devices.get(device)
        if entry is None:
            return ""
        profile = config.profiles.get(entry.profile)
        if profile is None:
            return ""
        return profile.control_kinds.get(control, "")

    def _encoder_names(self, device: str) -> list[str]:
        config = self._engine.config
        entry = config.devices.get(device)
        if entry is None:
            return []
        profile = config.profiles.get(entry.profile)
        if profile is None:
            return []
        return [name for name, kind in profile.control_kinds.items() if kind == "encoder"]

    def _warn_mismatch(self, event: InputEvent, target) -> None:
        key = (event.control, event.kind)
        if key in self._warned:
            return
        self._warned.add(key)
        LOGGER.warning(
            "Playback-Ziel für %s erwartet %s, empfängt aber %s; Ereignis wird verworfen",
            event.control,
            "einen Tastenwert" if target.kind == "button" else "einen absoluten Wert",
            event.kind,
        )
