"""grandMA2 Web Remote WebSocket client (facade).

Responsibilities: session handshake, keepalive, reconnect with backoff, a
single globally rate-limited send queue with control priority, dry-run mode and
graceful shutdown.  It knows nothing about HID devices or mapping.  Every name
that used to live in ``ma2pi.ma2_client`` is re-exported.
"""

from __future__ import annotations

from .errors import ConnectionClosed, HandshakeError, LoginError
from .transport import DryRunTransport, Transport, WebSocketTransport, encode_frame, ma2_uri
from .auth import ConnectionCheck, authenticate, check_connection
from .sendqueue import BackpressureGuard, SendQueue, TokenBucket
from .client import Ma2Client

__all__ = [
    "BackpressureGuard",
    "ConnectionCheck",
    "ConnectionClosed",
    "DryRunTransport",
    "HandshakeError",
    "LoginError",
    "Ma2Client",
    "SendQueue",
    "TokenBucket",
    "Transport",
    "WebSocketTransport",
    "authenticate",
    "check_connection",
    "encode_frame",
    "ma2_uri",
]
