"""UDP OSC receiver that dispatches routes to MSC or the Web Remote."""

from __future__ import annotations

import asyncio
import fcntl
import ipaddress
import logging
import socket
import struct
import sys
from collections.abc import Callable
from typing import Protocol

from ..config import AppConfig
from ..config.osc import OscRoute
from .match import match_pattern, substitute
from .msc import packet_for
from .parse import OscMessage, OscParseError, parse_packet
from .templates import protocol_routes

LOGGER = logging.getLogger("ma2pi.osc")

#: Datagrams queued at once; further arrivals are dropped until space frees.
BURST_LIMIT = 50
#: How long a failed bind waits before the next attempt.
BIND_RETRY_S = 2.0
SOURCE = "osc"
_LIMITED_BROADCAST = frozenset({"255.255.255.255", "<broadcast>"})


class CommandClient(Protocol):
    def command(self, text: str) -> None: ...


class OscReceiver:
    """Background UDP listener.  Off until ``enabled`` and :meth:`start`."""

    def __init__(
        self,
        config: AppConfig,
        client: CommandClient,
        *,
        dry_run: bool = False,
        on_activity: Callable[[str, str], None] | None = None,
        sendto: Callable[[bytes, str, int], None] | None = None,
    ) -> None:
        self._config = config
        self._client = client
        self._dry_run = dry_run
        self._on_activity = on_activity
        self._sendto = sendto or _udp_sendto
        self._transport: asyncio.DatagramTransport | None = None
        self._queue: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=BURST_LIMIT)
        self._bind_key: tuple[str, int] | None = None
        self._bind_warned: tuple[str, int] | None = None
        self._wake = asyncio.Event()
        self._stopping = False

    @property
    def listening(self) -> bool:
        return self._transport is not None

    def set_config(self, config: AppConfig) -> None:
        self._config = config
        self._wake.set()

    async def run(self) -> None:
        """Listen until cancelled; bind follows ``[osc]`` live."""

        self._stopping = False
        try:
            while not self._stopping:
                # Clear first so a save that lands during the bind is still set
                # when the loop checks, instead of being wiped afterwards.
                self._wake.clear()
                retry = await self._sync_socket()
                if self._stopping or self._wake.is_set():
                    continue
                data = await self._take(BIND_RETRY_S if retry else None)
                if data and not self._stopping:
                    self._handle_datagram(data)
        finally:
            await self._close_socket()

    async def close(self) -> None:
        self._stopping = True
        self._wake.set()
        await self._close_socket()

    async def _take(self, retry_after: float | None) -> bytes | None:
        """Next datagram, or None when config changed or a bind retry is due."""

        pending: list[asyncio.Task[object]] = [
            asyncio.create_task(self._queue.get(), name="ma2pi-osc-get"),
            asyncio.create_task(self._wake.wait(), name="ma2pi-osc-wake"),
        ]
        if retry_after is not None:
            pending.append(
                asyncio.create_task(asyncio.sleep(retry_after), name="ma2pi-osc-retry")
            )
        try:
            await asyncio.wait(set(pending), return_when=asyncio.FIRST_COMPLETED)
        finally:
            data = _finished_datagram(pending[0])
            await _drain(pending)
        return data

    async def _sync_socket(self) -> bool:
        """Bind to the current settings.  True means the bind failed and should retry."""

        osc = self._config.osc
        if not osc.enabled:
            await self._close_socket()
            self._bind_key = None
            return False
        key = (osc.bind, osc.port)
        if self._transport is not None and self._bind_key == key:
            return False
        await self._close_socket()
        self._bind_key = None
        await self._open_socket(osc.bind, osc.port)
        if self._transport is None:
            return True
        self._bind_key = key
        return False

    async def _open_socket(self, bind: str, port: int) -> None:
        loop = asyncio.get_running_loop()
        try:
            transport, _proto = await loop.create_datagram_endpoint(
                lambda: _OscProtocol(self._enqueue),
                local_addr=(bind, port),
                family=socket.AF_INET,
            )
        except OSError:
            self._transport = None
            if self._bind_warned != (bind, port):
                LOGGER.warning(
                    "OSC bind %s:%s fehlgeschlagen, neuer Versuch",
                    bind,
                    port,
                    exc_info=True,
                )
                self._bind_warned = (bind, port)
            return
        self._transport = transport
        self._bind_warned = None
        LOGGER.info("OSC lauscht auf %s:%s", bind, port)

    async def _close_socket(self) -> None:
        if self._transport is None:
            return
        transport, self._transport = self._transport, None
        transport.close()
        LOGGER.info("OSC-Empfänger gestoppt")

    def _enqueue(self, data: bytes) -> None:
        try:
            self._queue.put_nowait(data)
        except asyncio.QueueFull:
            LOGGER.warning("OSC-Stoß: Datagramm verworfen")

    def handle_datagram(self, data: bytes) -> None:
        """Process one datagram synchronously (tests and direct inject)."""

        self._handle_datagram(data)

    def _handle_datagram(self, data: bytes) -> None:
        try:
            messages = parse_packet(data)
        except OscParseError:
            LOGGER.debug("OSC-Paket verworfen", exc_info=True)
            return
        for message in messages:
            try:
                self._dispatch(message)
            except Exception:
                LOGGER.warning(
                    "OSC-Nachricht verworfen: %s", message.address, exc_info=True
                )

    def _routes(self) -> tuple[OscRoute, ...]:
        """Protocol translations first, then explicit command or MSC rows."""

        msc = self._config.osc.msc
        explicit = self._config.osc.routes
        if not msc.enabled:
            return tuple(route for route in explicit if route.via == "command")
        generated: list[OscRoute] = []
        for name in msc.protocols:
            generated.extend(protocol_routes(name, mode=msc.mode))
        return tuple(generated) + tuple(explicit)

    def _dispatch(self, message: OscMessage) -> None:
        for route in self._routes():
            captures = match_pattern(route.match, message.address)
            if captures is None:
                continue
            self._fire(route, message, captures)
            return

    def _fire(
        self, route: OscRoute, message: OscMessage, captures: dict[str, str]
    ) -> None:
        if route.via == "command":
            self._fire_command(route, message, captures)
            return
        self._fire_msc(route, message, captures)

    def _fire_command(
        self, route: OscRoute, message: OscMessage, captures: dict[str, str]
    ) -> None:
        text = substitute(route.text, captures, message.args).strip()
        if not text:
            return
        if not self._config.osc.allow_commands:
            LOGGER.info(
                "OSC %s → command unterdrückt (allow_commands=false): %s",
                message.address,
                text,
            )
            self._activity(message.address, f"command blocked: {text}")
            return
        if self._dry_run:
            LOGGER.info("dry-run: OSC command %s", text)
            self._activity(message.address, f"command dry-run: {text}")
            return
        self._client.command(text)
        self._activity(message.address, f"command: {text}")

    def _fire_msc(
        self, route: OscRoute, message: OscMessage, captures: dict[str, str]
    ) -> None:
        fields = {
            key: substitute(getattr(route, key), captures, message.args)
            for key in ("cue", "page", "exec", "time", "fader", "value", "macro")
        }
        try:
            msc = self._config.osc.msc
            packet = packet_for(
                route.command,
                **fields,
                send=msc.send,
                device=msc.device,
                group=msc.group,
            )
        except (ValueError, TypeError) as exc:
            LOGGER.warning("OSC MSC %s: %s", message.address, exc)
            return
        host = self._msc_host()
        port = self._config.osc.msc.port
        if not host:
            LOGGER.warning("OSC MSC: kein Zielhost")
            return
        if self._dry_run:
            LOGGER.info(
                "dry-run: OSC MSC %s → %s:%s %s",
                route.command,
                host,
                port,
                packet.hex(" "),
            )
            self._activity(
                message.address, f"msc {route.command} dry-run → {host}:{port}"
            )
            return
        try:
            self._sendto(packet, host, port)
        except OSError:
            LOGGER.exception("OSC MSC-Senden an %s:%s fehlgeschlagen", host, port)
            return
        self._activity(message.address, f"msc {route.command} → {host}:{port}")

    def _msc_host(self) -> str | None:
        host = self._config.osc.msc.host
        if host:
            return host
        return self._config.ma2.host or None

    def _activity(self, address: str, detail: str) -> None:
        if self._on_activity is not None:
            self._on_activity(address, detail)


def _finished_datagram(get: asyncio.Task[object]) -> bytes | None:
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
    """Cancel waiters left by :meth:`OscReceiver._take` and wait them out.

    A stop cancels ``run`` while those waiters are still pending.  Draining
    them has to finish even though this task is already marked cancelled,
    otherwise the loop reports them destroyed while pending.
    """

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


def is_broadcast_host(host: str, broadcasts: set[str] | None = None) -> bool:
    """True for the limited broadcast and for a local interface broadcast."""

    if host in _LIMITED_BROADCAST:
        return True
    known = local_broadcast_addresses() if broadcasts is None else broadcasts
    try:
        address = ipaddress.IPv4Address(host)
    except ValueError:
        return False
    if int(address) == 0xFFFFFFFF:
        return True
    return str(address) in known


def local_broadcast_addresses() -> set[str]:
    """IPv4 broadcast addresses of the local interfaces.  Empty if unknown."""

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    found: set[str] = set()
    try:
        try:
            names = socket.if_nameindex()
        except OSError:
            return set()
        for _index, name in names:
            address = _interface_broadcast(sock, name)
            if address and address != "0.0.0.0":
                found.add(address)
    finally:
        sock.close()
    return found


def _interface_broadcast(sock: socket.socket, name: str) -> str | None:
    """Read one interface broadcast, or None when the interface has none."""

    if sys.platform == "darwin":
        # SIOCGIFBRDADDR encodes a 32-byte ifreq.  sockaddr starts at byte 16;
        # the IPv4 address sits at byte 20.
        request, size, ip_at = 0xC0206923, 32, 20
    elif sys.platform == "linux":
        # SIOCGIFBRDADDR is 0x8919.  ifreq is 40 bytes; the address is at 20.
        request, size, ip_at = 0x8919, 40, 20
    else:
        return None
    buffer = struct.pack("16s", name.encode()[:15]) + b"\x00" * (size - 16)
    try:
        out = fcntl.ioctl(sock.fileno(), request, buffer)
    except OSError:
        return None
    if len(out) < ip_at + 4:
        return None
    return socket.inet_ntoa(out[ip_at : ip_at + 4])


def _udp_sendto(packet: bytes, host: str, port: int) -> None:
    if is_broadcast_host(host):
        raise OSError("Broadcast ist für OSC-MSC nicht erlaubt")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Refuse the broadcast bit; unicast only.  A directed broadcast the
        # interface list missed still fails here with EACCES.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 0)
        try:
            sock.sendto(packet, (host, port))
        except PermissionError as exc:
            raise OSError("Broadcast ist für OSC-MSC nicht erlaubt") from exc
    finally:
        sock.close()


class _OscProtocol(asyncio.DatagramProtocol):
    def __init__(self, enqueue: Callable[[bytes], None]) -> None:
        self._enqueue = enqueue

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        self._enqueue(data)
