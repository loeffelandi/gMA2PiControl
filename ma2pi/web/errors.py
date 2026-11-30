"""JSON error answers and the mapping from exceptions to them."""

from __future__ import annotations

import asyncio
from typing import Any

from aiohttp import web

from ..config import ConfigError
from ..ma2_client import ConnectionClosed, HandshakeError, LoginError
from ..network import (
    ApplyBusy as NetworkApplyBusy,
    LinkDown as NetworkLinkDown,
    NetworkError,
    NetworkUnavailable,
    NetworkValidationError,
    NoPending as NetworkNoPending,
    PendingExists as NetworkPendingExists,
)


from ..i18n import localize_detail, request_language


def json_error(status: int, error: str, detail: str = "") -> web.Response:
    payload: dict[str, Any] = {"error": error}
    if detail:
        payload["detail"] = localize_detail(detail, request_language.get(), error)
    return web.json_response(payload, status=status)


def network_error(exc: BaseException) -> web.Response:
    """Map network failures to the documented API errors."""
    if isinstance(exc, NetworkValidationError):
        return web.json_response(
            {
                "error": "validation_error",
                "field": exc.field,
                "detail": localize_detail(exc.message, request_language.get(), "validation_error"),
            },
            status=422,
        )
    if isinstance(exc, NetworkUnavailable):
        return json_error(503, "network_unavailable", str(exc))
    if isinstance(exc, NetworkApplyBusy):
        return json_error(409, "apply_busy", str(exc))
    if isinstance(exc, NetworkPendingExists):
        return json_error(409, "pending_exists", str(exc))
    if isinstance(exc, NetworkNoPending):
        return json_error(409, "no_pending", str(exc))
    if isinstance(exc, NetworkLinkDown):
        return json_error(409, "link_down", str(exc))
    if isinstance(exc, (ValueError, TypeError)):
        return json_error(422, "invalid_request", str(exc))
    if isinstance(exc, NetworkError):
        return json_error(500, "apply_failed", str(exc))
    return json_error(500, "apply_failed", str(exc))


def apply_error(exc: BaseException) -> web.Response:
    """Map configuration/connection failures to JSON without leaking secrets."""

    if isinstance(exc, ConfigError):
        payload: dict[str, Any] = {
            "error": "validation_error",
            "detail": localize_detail(str(exc), request_language.get(), "validation_error"),
        }
        if exc.path:
            payload["field"] = exc.path
        return web.json_response(payload, status=422)
    if isinstance(exc, (LoginError, HandshakeError, ConnectionClosed, asyncio.TimeoutError)):
        return json_error(422, "connection_failed", str(exc))
    if isinstance(exc, OSError):
        return json_error(502, "unreachable", str(exc))
    if isinstance(exc, (ValueError, TypeError)):
        return json_error(422, "invalid_request", str(exc))
    return json_error(500, "config_failed", str(exc))
