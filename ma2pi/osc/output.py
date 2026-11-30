"""UDP listener that turns grandMA2 Ethernet MSC into OSC."""

from __future__ import annotations

import asyncio
import logging
import socket
from collections.abc import Callable
from typing import Any

from ..config import AppConfig
from ..config.osc import OscOutTarget
from .emit import osc_payloads
from .msc import accepts_device, parse_ethernet
from .parse import encode_message
from .receiver import BIND_RETRY_S, BURST_LIMIT, is_broadcast_host

LOGGER = logging.getLogger("ma2pi.osc")


class OscOutput:
    """Background MSC listener.  Off until ``osc.out.enabled`` and :meth:`start`."""

    def __init__(
        self,
        config: AppConfig,
        *,
        dry_run: bool = False,
        on_activity: Callable[[str, str], None] | None = None,
        sendto: Callable[[bytes, str, int], None] | None = None,
    ) -> None:
        self._config = config
        self._dry_run = dry_run
        self._on_activity = on_activity
        self._sendto = sendto or send_osc
        self._transport: asyncio.DatagramTransport | None = None
        self._queue: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=BURST_LIMIT)
        self._bind_key: int | None = None
        self._bind_warned: int | None = None
        self._wake = asyncio.Event()
        self._stopping = False

    @property
    def listening(self) -> bool:
        return self._transport is not None

    def set_config(self, config: AppConfig) -> None:
        self._config = config
        self._wake.set()

    def handle_datagram(self, data: bytes) -> None:
        """Process one datagram synchronously (tests and direct inject)."""

        self._handle(data)

    async def run(self) -> None:
        """Listen until cancelled; the socket follows ``[osc.out]`` live."""

        self._stopping = False
        try:
            while not self._stopping:
                self._wake.clear()
                retry = await self._sync_socket()
                if self._stopping or self._wake.is_set():
                    continue
                data = await self._take(BIND_RETRY_S if retry else None)
                if data and not self._stopping:
                    self._handle(data)
        finally:
            await self._close_socket()

    async def close(self) -> None:
        self._stopping = True
        self._wake.set()
        await self._close_socket()

    async def _sync_socket(self) -> bool:
        out = self._config.osc.out
        if not out.enabled:
            await self._close_socket()
            self._bind_key = None
            return False
        if self._transport is not None and self._bind_key == out.port:
            return False
        await self._close_socket()
        self._bind_key = None
        await self._open_socket(out.port)
        if self._transport is None:
            return True
        self._bind_key = out.port
        return False

    async def _open_socket(self, port: int) -> None:
        loop = asyncio.get_running_loop()
        try:
            transport, _proto = await loop.create_datagram_endpoint(
                lambda: _Protocol(self._enqueue),
                local_addr=("0.0.0.0", port),
                family=socket.AF_INET,
            )
        except OSError:
            self._transport = None
            if self._bind_warned != port:
                LOGGER.warning("OSC-Ausgang bind :%s fehlgeschlagen, neuer Versuch", port, exc_info=True)
                self._bind_warned = port
            return
        self._transport = transport
        self._bind_warned = None
        LOGGER.info("OSC-Ausgang lauscht auf Port %s", port)

    async def _close_socket(self) -> None:
        if self._transport is None:
            return
        transport, self._transport = self._transport, None
        transport.close()
        LOGGER.info("OSC-Ausgang gestoppt")

    def _enqueue(self, data: bytes) -> None:
        try:
            self._queue.put_nowait(data)
        except asyncio.QueueFull:
            LOGGER.warning("OSC-Ausgang-Stoß: Datagramm verworfen")

    async def _take(self, retry_after: float | None) -> bytes | None:
        pending: list[asyncio.Task[object]] = [
            asyncio.create_task(self._queue.get(), name="ma2pi-osc-out-get"),
            asyncio.create_task(self._wake.wait(), name="ma2pi-osc-out-wake"),
        ]
        if retry_after is not None:
            pending.append(asyncio.create_task(asyncio.sleep(retry_after), name="ma2pi-osc-out-retry"))
        try:
            await asyncio.wait(set(pending), return_when=asyncio.FIRST_COMPLETED)
        finally:
            data = _finished(pending[0])
            await _drain(pending)
        return data

    def _handle(self, data: bytes) -> None:
        try:
            event = parse_ethernet(data)
        except Exception:
            LOGGER.debug("MSC-Paket verworfen", exc_info=True)
            return
        if event is None:
            return
        settings = self._config.osc.out
        if not accepts_device(event.device, device=settings.device, group=settings.group):
            return
        try:
            payloads = osc_payloads(event, self._config.osc.out)
        except Exception:
            LOGGER.warning("OSC-Ausgang: Übersetzung verworfen", exc_info=True)
            return
        self._deliver(payloads)

    def _deliver(self, payloads: tuple[tuple[str, tuple[Any, ...]], ...]) -> None:
        targets = self._config.osc.out.targets
        if self._dry_run:
            _log_dry_run(payloads, targets)
            return
        for address, args in payloads:
            packet = encode_message(address, *args)
            label = _label(address, args)
            for target in targets:
                self._send_one(packet, label, target.host, target.port)

    def _send_one(self, packet: bytes, address: str, host: str, port: int) -> None:
        try:
            self._sendto(packet, host, port)
        except OSError:
            LOGGER.warning("OSC-Senden an %s:%s fehlgeschlagen", host, port, exc_info=True)
            return
        LOGGER.info("OSC %s → %s:%s", address, host, port)
        if self._on_activity is not None:
            self._on_activity(address, f"→ {host}:{port}")


def send_osc(packet: bytes, host: str, port: int) -> None:
    """Send one OSC datagram.  Broadcast is allowed; MSC to the console is not."""

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1 if is_broadcast_host(host) else 0)
        sock.sendto(packet, (host, port))
    finally:
        sock.close()


def _label(address: str, args: tuple[Any, ...]) -> str:
    if len(args) == 1 and isinstance(args[0], float):
        return f"{address} {args[0]:.3f}"
    return address


def _log_dry_run(
    payloads: tuple[tuple[str, tuple[Any, ...]], ...],
    targets: tuple[OscOutTarget, ...],
) -> None:
    for address, args in payloads:
        label = _label(address, args)
        if not targets:
            LOGGER.info("dry-run: OSC %s", label)
            continue
        for target in targets:
            LOGGER.info("dry-run: OSC %s → %s:%s", label, target.host, target.port)


def _finished(get: asyncio.Task[object]) -> bytes | None:
    if not get.done() or get.cancelled():
        return None
    try:
        item = get.result()
    except Exception:
        return None
    if isinstance(item, bytes) and item:
        return item
    return None


async def _drain(tasks: list[asyncio.Task[object]]) -> None:
    """Finish waiters even when ``run`` is already being cancelled."""

    for task in tasks:
        if not task.done():
            task.cancel()
    current = asyncio.current_task()
    parked = 0
    if current is not None:
        while current.cancelling():
            current.uncancel()
            parked += 1
    try:
        await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        if current is not None:
            for _ in range(parked):
                current.cancel()


class _Protocol(asyncio.DatagramProtocol):
    def __init__(self, enqueue: Callable[[bytes], None]) -> None:
        self._enqueue = enqueue

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        self._enqueue(data)
