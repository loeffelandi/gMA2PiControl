"""WebSocket transports and the frame encoding."""

from __future__ import annotations

import contextlib
import json
from typing import Any, Protocol

from ..config import Ma2Settings
from .errors import ConnectionClosed


class Transport(Protocol):
    async def connect(self, uri: str) -> None: ...
    async def recv(self) -> str | bytes | None: ...
    async def send(self, payload: dict[str, Any]) -> None: ...
    async def close(self) -> None: ...
    def write_buffer_size(self) -> int: ...


class WebSocketTransport:
    """Production transport based on the ``websockets`` package."""

    def __init__(self) -> None:
        self._ws: Any = None

    async def connect(self, uri: str) -> None:
        import socket as _socket
        import websockets

        if self._ws is not None:
            await self.close()
        # grandMA2 onPC's embedded WebSocket server does not answer RFC 6455
        # PING control frames (verified on hardware: ping_interval=10 drops the
        # session after 20 s with 1011 keepalive ping timeout).  Keep
        # ping_interval=None and enable OS-level TCP keepalive instead.
        self._ws = await websockets.connect(
            uri,
            open_timeout=10,
            ping_interval=None,
            close_timeout=2.0,
            max_size=2 * 1024 * 1024,
        )
        transport = getattr(self._ws, "transport", None)
        sock = transport.get_extra_info("socket") if transport is not None else None
        if sock is not None:
            with contextlib.suppress(OSError):
                sock.setsockopt(_socket.SOL_SOCKET, _socket.SO_KEEPALIVE, 1)

    async def recv(self) -> str | bytes | None:
        assert self._ws is not None
        try:
            return await self._ws.recv()
        except Exception as exc:  # websockets ConnectionClosed
            raise ConnectionClosed(str(exc)) from exc

    async def send(self, payload: dict[str, Any]) -> None:
        assert self._ws is not None
        try:
            await self._ws.send(encode_frame(payload))
        except Exception as exc:
            raise ConnectionClosed(str(exc)) from exc

    async def close(self) -> None:
        if self._ws is not None:
            with contextlib.suppress(Exception):
                await self._ws.close()
            self._ws = None

    def write_buffer_size(self) -> int:
        if self._ws is None:
            return 0
        transport = getattr(self._ws, "transport", None)
        if transport is None:
            return 0
        try:
            return int(transport.get_write_buffer_size())
        except Exception:
            return 0


class DryRunTransport:
    """Logs frames and never opens a socket."""

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    async def connect(self, uri: str) -> None:  # pragma: no cover - never used
        raise AssertionError("DryRunTransport must not connect")

    async def recv(self) -> str | bytes | None:  # pragma: no cover
        raise AssertionError("DryRunTransport must not receive")

    async def send(self, payload: dict[str, Any]) -> None:
        self.sent.append(payload)

    async def close(self) -> None:
        return None

    def write_buffer_size(self) -> int:
        return 0


def ma2_uri(ma2: Ma2Settings) -> str:
    """Return the WebSocket URI for a MA2 target."""

    return f"ws://{ma2.host}:{ma2.port}{ma2.path}"


def encode_frame(payload: dict[str, Any]) -> str:
    """Serialise a frame exactly the way the onPC Web Remote expects it.

    onPC matches the ``login`` request against the raw JSON text: a frame with
    spaces after ``:`` or ``,`` (``json.dumps``' default) is answered with
    ``{"result": false}`` even for correct credentials, while the compact form
    logs in successfully.  Measured against onPC 3.9 with the same session id
    and password hash, so the separators are not cosmetic.
    """

    return json.dumps(payload, separators=(",", ":"))
