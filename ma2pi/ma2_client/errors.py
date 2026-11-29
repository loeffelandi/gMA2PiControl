"""Errors of the Web Remote session."""

from __future__ import annotations


class LoginError(RuntimeError):
    """The server rejected the credentials."""


class HandshakeError(RuntimeError):
    """The server did not complete the expected handshake."""


class ConnectionClosed(RuntimeError):
    """The peer closed the connection."""
