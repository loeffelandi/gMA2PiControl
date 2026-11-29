"""``Ma2Client``: session lifecycle, send loop and action dispatch."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import random
import time
from collections import Counter, deque
from typing import Any, Awaitable, Callable

from .. import frames, hardkeys
from ..actions import Action, Command, EncoderAttribute, EncoderPress, EncoderResolution, EncoderSlot, PlaybackButton, PlaybackFader, PlaybacksRequest, Press, Release, ToggleScreenMode
from ..config import AppConfig
from ..encoder_page import EncoderPage
from ..logging_setup import log_frame
from ..screen_helper import ScreenHelper
from .auth import authenticate, login_response, read_json, server_ready
from .errors import ConnectionClosed, HandshakeError, LoginError
from .sendqueue import BackpressureGuard, SendQueue, TokenBucket
from .transport import DryRunTransport, Transport, WebSocketTransport

LOGGER = logging.getLogger("ma2pi.client")


def _format_delta(value: float) -> str:
    text = f"{value:+.6f}".rstrip("0").rstrip(".")
    if text in {"+0", "-0"}:
        return "+0"
    return text


class Ma2Client:
    """Rate-limited, reconnecting client for one onPC target."""

    def __init__(
        self,
        config: AppConfig,
        *,
        transport: Transport | None = None,
        dry_run: bool = False,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        jitter_source: Callable[[], float] = random.random,
    ) -> None:
        self.config = config
        self._transport = transport or (DryRunTransport() if dry_run else WebSocketTransport())
        self.dry_run = dry_run
        self._clock = clock
        self._sleep = sleep
        self._jitter = jitter_source
        self._queue = SendQueue()
        self._limiter = TokenBucket(
            config.rate_limit.messages_per_second,
            config.rate_limit.burst,
            clock=clock,
            sleep=sleep,
        )
        self._guard = BackpressureGuard()
        self._session: int | None = None
        self._authenticated = False
        self._shutting_down = False
        self._stop_sender = False
        self._sender_task: asyncio.Task[None] | None = None
        self._session_task: asyncio.Task[None] | None = None
        self._keepalive_task: asyncio.Task[None] | None = None
        self._backpressure_task: asyncio.Task[None] | None = None
        self._connection_lost_callbacks: list[Callable[[], None]] = []
        self._connection_established_callbacks: list[Callable[[], None]] = []
        self._playback_responses: asyncio.Queue[dict[str, Any]] = asyncio.Queue(
            maxsize=16
        )
        self._page = EncoderPage()
        self._page_updated = asyncio.Event()
        self._page_task: asyncio.Task[None] | None = None
        self._screen_mode = False
        self._screen_modifier_held = False
        self._cmdline_text = ""
        self._led = None
        self._screen_helper = ScreenHelper(config.screen_helper)
        self._rest: dict[tuple[str, int], float] = {}
        self.frames_sent = 0
        self.by_type: Counter[str] = Counter()
        self.last_frame_types: deque[str] = deque(maxlen=50)
        self.sent_frames: list[dict[str, Any]] = []
        self.on_frame: Callable[[str, dict[str, Any]], None] | None = None
        self.reconnects = 0
        self.login_failures = 0
        self.last_error: str | None = None

    # -- public state -----------------------------------------------------

    @property
    def authenticated(self) -> bool:
        return self._authenticated

    @property
    def session(self) -> int | None:
        return self._session

    @property
    def queue(self) -> SendQueue:
        return self._queue

    @property
    def limiter(self) -> TokenBucket:
        return self._limiter

    @property
    def screen_mode(self) -> bool:
        """True while the encoders are hard-wired to the screen encoders."""

        return self._screen_mode

    @property
    def screen_modifier_held(self) -> bool:
        """True while the momentary screen modifier (``mapping.screen_mode``) is held."""

        return self._screen_modifier_held

    @property
    def screen_encoder_active(self) -> bool:
        """Effective mode: the fixed screen mode or the held momentary modifier."""

        return self._screen_mode or self._screen_modifier_held

    @property
    def connected(self) -> bool:
        return self._authenticated

    def add_connection_lost_callback(self, callback: Callable[[], None]) -> None:
        self._connection_lost_callbacks.append(callback)

    def add_connection_established_callback(self, callback: Callable[[], None]) -> None:
        self._connection_established_callbacks.append(callback)

    @property
    def playback_responses(self) -> "asyncio.Queue[dict[str, Any]]":
        """Playback snapshots pushed by the console, in arrival order."""

        return self._playback_responses

    # -- action entry points ---------------------------------------------

    def press(self, keyname: str, hold: bool = False) -> None:
        self._submit(Press(keyname, hold))

    def release(self, keyname: str) -> None:
        self._submit(Release(keyname))

    def command(self, text: str) -> None:
        self._submit(Command(text))

    def encoder_slot(self, slot: int, delta: float, screen: bool = False) -> None:
        self._submit(EncoderSlot(slot, delta, screen=screen))

    def encoder_attribute(self, name: str, value: float) -> None:
        self._submit(EncoderAttribute(name, value))

    def toggle_screen_mode(self) -> None:
        self._submit(ToggleScreenMode())

    def set_led(self, led) -> None:
        """Attach an LED output; it follows the encoder mode."""

        self._led = led

    def set_screen_modifier(self, held: bool) -> None:
        """Follow the engine's momentary screen-encoder modifier."""

        if held == self._screen_modifier_held:
            return
        self._screen_modifier_held = held
        LOGGER.info("Screen-Encoder-Modifier %s", "gehalten" if held else "losgelassen")
        self._refresh_mode_led()

    def _refresh_mode_led(self) -> None:
        """Show the effective encoder mode on the ASL LED."""

        if self._led is None:
            LOGGER.debug("Modus-LED: kein LED-Ausgang verbunden")
            return
        if self.config.graph.standard_scenarios != "on":
            return  # the signal graph shows the mode
        try:
            self._led.set_mode_color(self.screen_encoder_active)
        except Exception:
            LOGGER.exception("Modus-LED konnte nicht gesetzt werden")

    def encoder_press(self, slot: int, pressed: bool, screen: bool = False) -> None:
        self._submit(EncoderPress(slot, pressed, screen=screen))

    def encoder_resolution(self, slot: int, screen: bool = False) -> None:
        self._submit(EncoderResolution(slot, screen=screen))

    def playback_button(
        self, page: int, executor: int, button: int, pressed: bool
    ) -> None:
        self._submit(
            PlaybackButton(page, executor, button, pressed, released=not pressed)
        )

    def playback_fader(self, page: int, executor: int, value: float) -> None:
        self._submit(PlaybackFader(page, executor, value))

    def request_playbacks(
        self,
        page: int | str,
        start: int,
        count: int,
        items_type: int,
        view: int,
    ) -> None:
        """Ask for the executor states of one page block."""

        self._submit(PlaybacksRequest(page, start, count, items_type, view))

    def screen_shortcut(self, screen: int) -> None:
        """Select an onPC screen via the PC-keyboard helper (not the WebSocket)."""

        if self.dry_run:
            LOGGER.info("dry-run: Screen-Shortcut %d", screen)
            return
        self._screen_helper.send(screen)

    def _submit(self, action: Action) -> None:
        if self._shutting_down:
            return
        if not self._authenticated and not self.dry_run:
            LOGGER.debug("verwerfe Aktion ohne Session: %s", action)
            return
        self._queue.put(action)

    # -- lifecycle --------------------------------------------------------

    async def start(self) -> None:
        if self._sender_task is not None:
            return
        self.warn_unverified_hardkeys()
        self._sender_task = asyncio.create_task(self._sender_loop(), name="ma2pi-sender")
        self._backpressure_task = asyncio.create_task(
            self._backpressure_loop(), name="ma2pi-backpressure"
        )
        if self.dry_run:
            self._authenticated = True
            self._session = 0
            LOGGER.info("Dry-Run aktiv: keine WebSocket-Verbindung")
            return
        self._session_task = asyncio.create_task(self._session_loop(), name="ma2pi-session")

    async def run(self) -> None:
        """Run until shutdown is requested."""

        await self.start()
        assert self._session_task is not None
        with contextlib.suppress(asyncio.CancelledError):
            await self._session_task

    async def shutdown(self, timeout: float = 5.0) -> None:
        if self._shutting_down:
            return
        self._shutting_down = True
        drain_budget = max(0.0, min(timeout, 5.0) * 0.8)
        deadline = self._clock() + drain_budget
        while self._queue.total_depth and self._authenticated and self._clock() < deadline:
            await self._sleep(0.01)
        if self._authenticated:
            session = self._session or 0
            with contextlib.suppress(Exception):
                await asyncio.wait_for(
                    self._send_raw(frames.close_frame(session), "closeConnection"),
                    timeout=max(0.1, min(timeout * 0.2, 1.0)),
                )
        with contextlib.suppress(Exception):
            await asyncio.wait_for(
                self._transport.close(),
                timeout=max(0.1, min(timeout, 2.0)),
            )
        self._authenticated = False
        self._stop_sender = True
        for task in (
            self._keepalive_task,
            self._page_task,
            self._backpressure_task,
            self._session_task,
            self._sender_task,
        ):
            if task is not None and not task.done():
                task.cancel()
        for task in (
            self._keepalive_task,
            self._page_task,
            self._backpressure_task,
            self._session_task,
            self._sender_task,
        ):
            if task is not None:
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task
        self._queue.clear()
        self._screen_helper.close()

    # -- session loop -----------------------------------------------------

    def apply_config(self, config: AppConfig) -> None:
        """Use ``config`` for subsequent dispatch and reconnects."""

        self.config = config
        # The engine releases every held key before a swap; the momentary
        # modifier must not outlive the config that defined it.
        if self._screen_modifier_held:
            self._screen_modifier_held = False
            self._refresh_mode_led()
        self._limiter.rate = float(config.rate_limit.messages_per_second)
        self._limiter.burst = float(config.rate_limit.burst)
        self._screen_helper.close()
        self._screen_helper = ScreenHelper(config.screen_helper)

    async def reconnect(self) -> None:
        """Close the current session so the loop reconnects with the new config.

        The running session loop notices the closed transport and performs the
        normal handshake again, now using :attr:`config`.
        """

        if self.dry_run:
            return
        if self._authenticated and self._session is not None:
            with contextlib.suppress(Exception):
                await self._send_raw(frames.close_frame(self._session), "closeConnection")
        with contextlib.suppress(Exception):
            await self._transport.close()

    async def _session_loop(self) -> None:
        attempt = 0
        while not self._shutting_down:
            login_failed = False
            try:
                await self.connect_once()
                attempt = 0
                await self._read_loop()
                reason = "Verbindung vom Server beendet"
            except LoginError as exc:
                login_failed = True
                self.login_failures += 1
                self.last_error = str(exc)
                LOGGER.error("Login fehlgeschlagen: %s", exc)
                reason = f"login: {exc}"
            except (ConnectionClosed, OSError, HandshakeError, asyncio.TimeoutError) as exc:
                self.last_error = str(exc)
                LOGGER.warning("Verbindung fehlgeschlagen: %s", exc)
                reason = str(exc)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # pragma: no cover - defensive
                self.last_error = str(exc)
                LOGGER.exception("Unerwarteter Session-Fehler")
                reason = str(exc)
            await self._handle_disconnect(reason)
            if self._shutting_down:
                break
            attempt += 1
            delay = self._backoff_delay(attempt, login_failed)
            LOGGER.info("Reconnect in %.2f s (Versuch %d)", delay, attempt)
            self.reconnects += 1
            await self._sleep(delay)

    def _backoff_delay(self, attempt: int, login_failed: bool) -> float:
        cfg = self.config.reconnect
        base = min(cfg.max_delay, cfg.initial_delay * (2 ** min(attempt, 16)))
        jitter = base * cfg.jitter * (self._jitter() * 2.0 - 1.0)
        delay = max(0.05, base + jitter)
        if login_failed:
            delay = max(delay, cfg.login_failure_delay)
        return delay

    async def connect_once(self) -> None:
        """Perform one connect + handshake.  Exposed for tests and tooling."""

        session = await authenticate(self._transport, self.config.ma2)

        self._session = session
        self._authenticated = True
        self.last_error = None
        LOGGER.info("MA2-Session %d authentifiziert", session)
        self._notify_connection_established()
        await self._send_raw(frames.preset_types_frame("full", session), "encoderPage")
        self._keepalive_task = asyncio.create_task(
            self._keepalive_loop(session), name="ma2pi-keepalive"
        )

    @staticmethod
    def _is_server_ready(message: dict[str, Any]) -> bool:
        return server_ready(message)

    @staticmethod
    def _is_login_response(message: dict[str, Any]) -> bool:
        return login_response(message)

    async def _read_loop(self) -> None:
        while not self._shutting_down:
            message = await self._recv_json(None)
            if message.get("responseType") == "playbacks":
                self._deliver_playbacks(message)
                continue
            text = message.get("text")
            if isinstance(text, str):
                # The console echoes the session's command line after every key.
                self._cmdline_text = text
            if self._page.update(message):
                self._page_updated.set()
            else:
                LOGGER.debug("rx message type=%s", frames.frame_type(message))

    def _deliver_playbacks(self, message: dict[str, Any]) -> None:
        """Hand a playback snapshot to the feedback task, dropping stale ones."""

        LOGGER.debug("rx playbacks: %s", message)
        try:
            self._playback_responses.put_nowait(message)
        except asyncio.QueueFull:
            with contextlib.suppress(asyncio.QueueEmpty):
                self._playback_responses.get_nowait()
            with contextlib.suppress(asyncio.QueueFull):
                self._playback_responses.put_nowait(message)
            LOGGER.debug("Playback-Antwort verworfen: Warteschlange voll")

    async def _recv_json(self, timeout: float | None) -> dict[str, Any]:
        return await read_json(self._transport, timeout)

    async def _keepalive_loop(self, session: int) -> None:
        try:
            while not self._shutting_down and self._authenticated:
                interval = self.config.ma2.keepalive_interval
                await self._sleep(interval)
                if not self._authenticated or self._shutting_down:
                    break
                await self._send_raw(frames.keepalive_frame(session), "keepalive")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            LOGGER.warning("Keepalive fehlgeschlagen: %s", exc)
            await self._transport.close()

    async def _handle_disconnect(self, reason: str) -> None:
        was_connected = self._authenticated or self._session is not None
        self._authenticated = False
        self._session = None
        for attr in ("_keepalive_task", "_page_task"):
            task = getattr(self, attr, None)
            if task is not None:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task
                setattr(self, attr, None)
        if was_connected:
            with contextlib.suppress(Exception):
                await self._transport.close()
        self._page = EncoderPage()
        self._page_updated.clear()
        self._cmdline_text = ""
        self._rest.clear()
        self._queue.clear()
        while True:
            try:
                self._playback_responses.get_nowait()
            except asyncio.QueueEmpty:
                break
        if was_connected:
            LOGGER.warning("Session beendet: %s", reason)
            if self._screen_modifier_held:
                self._screen_modifier_held = False
                self._refresh_mode_led()
            if self._led is not None and self.config.graph.standard_scenarios == "on":
                with contextlib.suppress(Exception):
                    self._led.set_nipple(False)
            for callback in list(self._connection_lost_callbacks):
                try:
                    callback()
                except Exception:
                    LOGGER.exception("Connection-Lost-Callback fehlgeschlagen")

    def _notify_connection_established(self) -> None:
        for callback in list(self._connection_established_callbacks):
            try:
                callback()
            except Exception:
                LOGGER.exception("Connection-Established-Callback fehlgeschlagen")

    # -- sending ----------------------------------------------------------

    async def _sender_loop(self) -> None:
        while not self._stop_sender:
            try:
                action = await asyncio.wait_for(self._queue.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                raise
            if not self._authenticated:
                LOGGER.debug("verwerfe gepufferte Aktion nach Disconnect: %s", action)
                continue
            await self._limiter.acquire()
            try:
                await self._dispatch(action)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                LOGGER.warning("Senden fehlgeschlagen: %s", exc)
                self.last_error = str(exc)
                await self._transport.close()

    def warn_unverified_hardkeys(self) -> None:
        """Log all configured but unverified hardkeys once at startup."""

        if self.dry_run or self.config.ma2.hardkey_transport != "lua":
            return
        for name, entry in sorted(self.config.hardkeys.items()):
            if not entry.verified:
                LOGGER.warning(
                    "Hardkey %s (code %d) ist nicht verifiziert und wird nicht gesendet",
                    name,
                    entry.code,
                )

    def _hardkey_frame(
        self,
        keyname: str,
        pressed: bool,
        session: int,
        ma2: Any,
        hold: bool = False,
    ) -> dict[str, Any] | None:
        if ma2.hardkey_transport == "native":
            if keyname not in hardkeys.WEB_REMOTE_KEYNAMES:
                LOGGER.error(
                    "Hardkey %s hat keinen Web-Remote-Keyname; native Transport nicht möglich",
                    keyname,
                )
                return None
            return frames.keyname_frame(
                keyname,
                pressed,
                session,
                ma2.hardkey_press_value,
                ma2.hardkey_release_value,
            )

        entry = self.config.hardkeys.get(keyname)
        if entry is None:
            LOGGER.error("Kein Keycode für Hardkey %s konfiguriert", keyname)
            return None
        if not entry.verified:
            LOGGER.warning(
                "Hardkey %s (code %d) ist nicht verifiziert; Frame verworfen",
                keyname,
                entry.code,
            )
            return None
        return frames.lua_hardkey_frame(entry.code, pressed, session, hold)

    def _encoder_index(self, slot: int, *, screen: bool = False) -> int | None:
        """Resolve the hardware encoder index (number - 1) a slot addresses.

        Attribute mode uses the four attribute encoders (0-3) and the onPC
        routes them to the current feature.  Screen mode, or ``screen`` forced
        for one action (MA held), uses the configured screen encoder 5-10.
        """

        if screen or self._screen_mode:
            number = self.config.mapping.screen_encoders.get(slot)
            if number is None:
                LOGGER.warning(
                    "Screen-Modus aktiv, aber kein screen_encoders.%d konfiguriert",
                    slot,
                )
                return None
            return number - 1
        return slot - 1

    async def _dispatch(self, action: Action) -> None:
        assert self._session is not None
        if isinstance(action, ToggleScreenMode):
            self._toggle_screen_mode()
            return
        built = await self._build_frame(action, self._session)
        if built is None:
            return
        frame, kind = built
        await self._send_raw(frame, kind)
        if kind == "encoderResolution":
            self._schedule_page_refresh()

    async def _build_frame(
        self, action: Action, session: int
    ) -> tuple[dict[str, Any], str] | None:
        """Translate an action into ``(frame, kind)``; ``None`` sends nothing."""

        if isinstance(action, (Press, Release)):
            pressed = isinstance(action, Press)
            hold = action.hold if isinstance(action, Press) else False
            frame = self._hardkey_frame(
                action.keyname, pressed, session, self.config.ma2, hold
            )
            if frame is None:
                return None
            return frame, "hardkeyPress" if pressed else "hardkeyRelease"
        if isinstance(action, Command):
            return frames.command_frame(action.text, session), "command"
        if isinstance(action, PlaybackButton):
            return (
                frames.playbacks_user_input_button(
                    action.page,
                    action.executor,
                    action.button,
                    action.pressed,
                    action.released,
                    session,
                    cmdline=self._cmdline_text,
                ),
                "playbackButton",
            )
        if isinstance(action, PlaybackFader):
            return (
                frames.playbacks_user_input_fader(
                    action.page,
                    action.executor,
                    max(0.0, min(1.0, action.value)),
                    session,
                ),
                "playbackFader",
            )
        if isinstance(action, PlaybacksRequest):
            return (
                frames.playbacks_request(
                    action.start,
                    action.count,
                    action.page,
                    action.items_type,
                    action.view,
                    session,
                ),
                "playbacksRequest",
            )
        if isinstance(action, EncoderAttribute):
            return (
                frames.encoder_attribute_frame(action.name, action.value, session),
                "encoderAttribute",
            )
        if isinstance(action, EncoderSlot):
            return self._slot_frame(action, session)
        if isinstance(action, EncoderResolution):
            return await self._resolution_frame(action, session)
        if isinstance(action, EncoderPress):
            index = self._encoder_index(action.slot, screen=action.screen)
            if index is None:
                return None
            return (
                frames.lua_encoder_press_frame(index, action.pressed, session),
                "encoderPress",
            )
        raise TypeError(f"unbekannte Aktion {action!r}")  # pragma: no cover

    def _slot_frame(
        self, action: EncoderSlot, session: int
    ) -> tuple[dict[str, Any], str] | None:
        index = self._encoder_index(action.slot, screen=action.screen)
        if index is None:
            return None
        key = ("screen" if action.screen or self._screen_mode else "slot", action.slot)
        total = self._rest.get(key, 0.0) + action.delta
        steps = int(total)
        self._rest[key] = total - steps
        if steps == 0:
            return None
        return frames.lua_encoder_frame(index, steps, session), "encoderCanbus"

    async def _resolution_frame(
        self, action: EncoderResolution, session: int
    ) -> tuple[dict[str, Any], str] | None:
        if action.screen or self._screen_mode:
            LOGGER.warning(
                "Screen-Encoder haben keine Auflösung; Slot %d wird nicht umgeschaltet",
                action.slot,
            )
            return None
        if (
            not self.dry_run
            and self._authenticated
            and self._session_task is not None
            and not self._session_task.done()
        ):
            self._page_updated.clear()
            with contextlib.suppress(Exception):
                await self._send_raw(
                    frames.preset_types_frame("full", session), "encoderPage"
                )
                await asyncio.wait_for(self._page_updated.wait(), timeout=0.2)
        name = self._page.name_for(action.slot)
        if name is None:
            LOGGER.warning(
                "Encoder-Slot %d: kein Attribut bekannt, Auflösung nicht umgeschaltet",
                action.slot,
            )
            return None
        level = (self._page.resolution_for(action.slot) + 1) % 3
        LOGGER.info(
            "Encoder-Slot %d %s Auflösung: %s",
            action.slot,
            name,
            ("Normal", "Fine", "Ultra")[level],
        )
        return frames.encoder_resolution_frame(name, level, session), "encoderResolution"

    def _toggle_screen_mode(self) -> None:
        if not self._screen_mode and not self.config.mapping.screen_encoders:
            LOGGER.warning(
                "Screen-Modus ohne mapping.screen_encoders: Modus wechselt, "
                "es werden aber keine Encoder-Frames gesendet"
            )
        self._screen_mode = not self._screen_mode
        LOGGER.info("Encoder-Modus: %s", "Screen" if self._screen_mode else "Attribut")
        if self._led is not None and self.config.graph.standard_scenarios == "on":
            self._led.set_mode_color(self.screen_encoder_active)

    def _schedule_page_refresh(self) -> None:
        """Re-read the attribute model once, shortly after a resolution change."""

        if self.dry_run or self._shutting_down or not self._authenticated:
            return
        if self._page_task is not None and not self._page_task.done():
            return
        self._page_task = asyncio.create_task(
            self._refresh_page(), name="ma2pi-encoder-page"
        )

    async def _refresh_page(self) -> None:
        await asyncio.sleep(0.3)
        if not self._authenticated or self._shutting_down or self._session is None:
            return
        with contextlib.suppress(Exception):
            await self._send_raw(
                frames.preset_types_frame("full", self._session), "encoderPage"
            )

    async def _send_raw(
        self,
        frame: dict[str, Any],
        kind: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        await self._transport.send(frame)
        session = frame.get("session")
        fields = dict(extra or {})
        if "command" in frame:
            fields["command"] = frame["command"]
        if "keyname" in frame:
            fields["keyname"] = frame["keyname"]
            fields["value"] = frame["value"]
        if frame.get("requestType") == "playbacks_userInput":
            # Which executor was really addressed; the covered-slot redirect
            # and the bank offset are only visible here.
            fields["execIndex"] = frame.get("execIndex")
            fields["pageIndex"] = frame.get("pageIndex")
            fields["buttonId"] = frame.get("buttonId")
        if "name" in frame:
            fields["name"] = frame["name"]
            if "value" in frame:
                fields["value"] = frame["value"]
            if "resolution" in frame:
                fields["resolution"] = frame["resolution"]
        log_frame(
            LOGGER,
            "tx",
            kind,
            session if isinstance(session, int) else None,
            **fields,
        )
        self.frames_sent += 1
        self.by_type[kind] += 1
        self.last_frame_types.append(kind)
        self.sent_frames.append(frame)
        if len(self.sent_frames) > 1000:
            del self.sent_frames[:500]
        if self.on_frame is not None:
            try:
                self.on_frame(kind, frame)
            except Exception:  # pragma: no cover - a hook must not break sending
                LOGGER.debug("Frame-Hook fehlgeschlagen", exc_info=True)

    async def _backpressure_loop(self) -> None:
        try:
            while not self._stop_sender:
                await self._sleep(0.25)
                state = self._guard.observe(
                    self._clock(),
                    self._queue.control_depth,
                    self._transport.write_buffer_size(),
                )
                if state == "engaged":
                    self._limiter.multiplier = 0.5
                    LOGGER.warning(
                        "Backpressure aktiv: Rate auf %.1f/s halbiert (Queue %d)",
                        self._limiter.effective_rate,
                        self._queue.control_depth,
                    )
                elif state == "released":
                    self._limiter.multiplier = 1.0
                    LOGGER.info(
                        "Backpressure beendet: Rate wieder %.1f/s",
                        self._limiter.effective_rate,
                    )
        except asyncio.CancelledError:
            raise
