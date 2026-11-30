"""Request guards: DNS-rebinding/Origin, PIN, JSON writes, no CORS."""

from __future__ import annotations

import ipaddress
import socket
from typing import Any, Callable
from urllib.parse import urlsplit

from aiohttp import web

from ..i18n import negotiate, request_language
from .deps import current_config
from .errors import json_error
from .keys import PIN_COOKIE, PIN_SESSIONS_KEY, PUBLIC_API_PATHS

#: Header every write request must carry.  A simple HTML form POST cannot set
#: it, so it blocks trivial CSRF attempts without being an authentication.
REQUEST_HEADER = "X-Ma2pi-Request"

WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


@web.middleware
async def language_middleware(request: web.Request, handler: Callable) -> web.StreamResponse:
    """Remember the request language so error details can follow it."""

    token = request_language.set(negotiate(request.headers.get("Accept-Language")))
    try:
        return await handler(request)
    finally:
        request_language.reset(token)


def _extract_host(raw_host: str) -> str:
    value = raw_host.strip()
    if not value:
        return ""
    if value.startswith("["):
        end = value.find("]")
        return value[1:end] if end > 0 else value
    if ":" in value:
        host_part, _, _ = value.rpartition(":")
        return host_part
    return value


def _is_allowed_host(raw_host: str) -> bool:
    host = _extract_host(raw_host).rstrip(".").lower()
    if not host or host in {"localhost", "testserver"}:
        return True
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass
    if host.endswith(".local"):
        return True
    try:
        local_name = socket.gethostname().rstrip(".").lower()
    except Exception:
        local_name = ""
    if local_name:
        short_name = local_name.split(".", 1)[0]
        if host in {local_name, short_name}:
            return True
    return False


def _origin_matches_host(origin: str, request_host: str) -> bool:
    try:
        parsed = urlsplit(origin)
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False
    origin_netloc = parsed.netloc.lower()
    req_netloc = request_host.strip().lower()
    if origin_netloc == req_netloc:
        return True
    # Allow default-port omission (e.g. Origin http://10.0.0.1 vs Host 10.0.0.1:80).
    default_port = 80 if parsed.scheme == "http" else 443
    if parsed.port is None and f"{origin_netloc}:{default_port}" == req_netloc:
        return True
    return False


@web.middleware
async def host_origin_guard(
    request: web.Request, handler: Callable[[web.Request], Any]
) -> web.StreamResponse:
    """Reject external DNS-rebinding Host headers and foreign Origins."""

    raw_host = request.headers.get("Host", "")
    if raw_host and not _is_allowed_host(raw_host):
        return json_error(403, "forbidden_host", "Unzulässiger Host-Header")
    origin = request.headers.get("Origin")
    if origin and (
        request.method in WRITE_METHODS or request.path == "/api/events"
    ):
        if not _origin_matches_host(origin, raw_host or request.host):
            return json_error(403, "forbidden_origin", "Unzulässiger Origin-Header")
    return await handler(request)


@web.middleware
async def pin_guard(
    request: web.Request, handler: Callable[[web.Request], Any]
) -> web.StreamResponse:
    """Require a PIN session for every non-public API path when enabled."""

    config = current_config(request.app)
    if not config.web.pin_enabled:
        return await handler(request)
    if not request.path.startswith("/api/") or request.path in PUBLIC_API_PATHS:
        return await handler(request)
    token = request.cookies.get(PIN_COOKIE)
    if request.app[PIN_SESSIONS_KEY].valid(token):
        return await handler(request)
    return json_error(401, "pin_required", "PIN erforderlich")


@web.middleware
async def request_guard(
    request: web.Request, handler: Callable[[web.Request], Any]
) -> web.StreamResponse:
    """Enforce JSON writes and the custom request header.

    The guard only applies to ``/api`` write endpoints.  Reads stay open, as
    documented in ADR-0013 (LAN access model without login).
    """
    if request.method in WRITE_METHODS and request.path.startswith("/api/"):
        content_type = request.headers.get("Content-Type", "")
        if not content_type.lower().startswith("application/json"):
            return json_error(415, "unsupported_media_type", "JSON erwartet")
        if request.headers.get(REQUEST_HEADER) != "1":
            return json_error(403, "missing_request_header", f"{REQUEST_HEADER}: 1 fehlt")
    return await handler(request)


@web.middleware
async def no_cors(
    request: web.Request, handler: Callable[[web.Request], Any]
) -> web.StreamResponse:
    """Serve same-origin only; never advertise CORS headers."""
    response = await handler(request)
    response.headers.pop("Access-Control-Allow-Origin", None)
    return response
