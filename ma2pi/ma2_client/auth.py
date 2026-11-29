"""Handshake, login and the stand-alone connection test."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable

from .. import frames
from ..config import AppConfig, Ma2Settings
from .errors import ConnectionClosed, HandshakeError, LoginError
from .transport import Transport, WebSocketTransport, ma2_uri

if TYPE_CHECKING:
    from .client import Ma2Client


async def read_json(transport: Transport, timeout: float | None) -> dict[str, Any]:
    try:
        if timeout is None:
            raw = await transport.recv()
        else:
            raw = await asyncio.wait_for(transport.recv(), timeout)
    except asyncio.TimeoutError:
        raise
    if raw is None:
        raise ConnectionClosed("Server hat die Verbindung geschlossen")
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "replace")
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HandshakeError(f"ungültiges JSON: {raw[:120]!r}") from exc
    if not isinstance(value, dict):
        raise HandshakeError("JSON-Frame ist kein Objekt")
    return value


def server_ready(message: dict[str, Any]) -> bool:
    return message.get("status") == "server ready" or message.get("appType") == "gma2"


def login_response(message: dict[str, Any]) -> bool:
    return message.get("requestType") == "loginResponse" or "result" in message


async def authenticate(
    transport: Transport,
    ma2: Ma2Settings,
    *,
    password: str | None = None,
) -> int:
    """Run the session/login handshake and return the session id.

    A password passed explicitly is used instead of ``ma2.read_password()`` so
    the configuration UI can test new credentials before they are stored.  The
    password never appears in an error or log message.
    """

    await transport.connect(ma2_uri(ma2))
    try:
        async with asyncio.timeout(ma2.login_timeout):
            message = await read_json(transport, ma2.login_timeout)
            while not server_ready(message):
                message = await read_json(transport, ma2.login_timeout)

            await transport.send(frames.session_request_frame())

            message = await read_json(transport, ma2.login_timeout)
            while "session" not in message:
                message = await read_json(transport, ma2.login_timeout)
            session = message.get("session")
            if not isinstance(session, int) or session <= 0:
                raise HandshakeError(f"ungültige Session-ID in {message!r}")

            secret = password if password is not None else ma2.read_password()
            digest = hashlib.md5(secret.encode("utf-8")).hexdigest()
            await transport.send(frames.login_frame(ma2.username, digest, session))

            message = await read_json(transport, ma2.login_timeout)
            while not login_response(message):
                message = await read_json(transport, ma2.login_timeout)
            result = message.get("result")
            if isinstance(result, dict):
                result = result.get("result")
            if result is not True:
                raise LoginError(message.get("error") or "ungültige Zugangsdaten")

            return session
    except BaseException:
        with contextlib.suppress(Exception):
            await transport.close()
        raise


@dataclass(frozen=True, slots=True)
class ConnectionCheck:
    """Result of a connection test; never carries the password."""

    session: int
    username: str
    target: str
    reused: bool = False


def _secret(ma2: Ma2Settings) -> str | None:
    try:
        return ma2.read_password()
    except Exception:
        return None


async def check_connection(
    config: AppConfig,
    *,
    password: str | None = None,
    active: "Ma2Client | None" = None,
    transport_factory: Callable[[], Transport] | None = None,
) -> ConnectionCheck:
    """Test credentials without disturbing a running session.

    When ``active`` is already authenticated with the same target, user and
    password, its session is reused and no second connection is opened.  For a
    different target or changed credentials a short-lived session is opened,
    logged in and closed again with ``closeConnection``.
    """

    ma2 = config.ma2
    target = ma2_uri(ma2)
    secret = password if password is not None else ma2.read_password()

    if active is not None and active.authenticated and active.session is not None:
        current = active.config.ma2
        if ma2_uri(current) == target and current.username == ma2.username:
            if _secret(current) == secret:
                return ConnectionCheck(
                    session=active.session,
                    username=ma2.username,
                    target=target,
                    reused=True,
                )

    transport = (transport_factory or WebSocketTransport)()
    try:
        session = await authenticate(transport, ma2, password=secret)
        with contextlib.suppress(Exception):
            await transport.send(frames.close_frame(session))
        return ConnectionCheck(session=session, username=ma2.username, target=target)
    finally:
        with contextlib.suppress(Exception):
            await transport.close()
