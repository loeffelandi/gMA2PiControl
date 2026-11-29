"""``POST /mcp``: the Model Context Protocol endpoint for agents.

Not under ``/api/``, so ``pin_guard`` and ``request_guard`` do not apply; the
bearer token and the JSON content type are checked here.  ``host_origin_guard``
still covers the foreign-Origin case for this write.
"""

from __future__ import annotations

import hmac

from aiohttp import web

from ..deps import current_config
from ..errors import json_error

ALLOWED_METHODS = "POST"


def _unauthorized(detail: str) -> web.Response:
    response = json_error(401, "mcp_unauthorized", detail)
    response.headers["WWW-Authenticate"] = 'Bearer realm="ma2pi"'
    return response


def _auth_error(request: web.Request) -> web.Response | None:
    config = current_config(request.app)
    token = config.mcp.token
    if token:
        header = request.headers.get("Authorization", "")
        scheme, _, value = header.partition(" ")
        if scheme.lower() == "bearer" and hmac.compare_digest(value.strip().encode(), token.encode()):
            return None
        return _unauthorized("Bearer-Token fehlt oder ist falsch")
    if config.web.pin_enabled:
        return _unauthorized("Bei aktiver PIN-Sperre braucht /mcp ein MCP-Token (mcp.token)")
    return None


async def post_mcp(request: web.Request) -> web.Response:
    denied = _auth_error(request)
    if denied is not None:
        return denied
    if not request.headers.get("Content-Type", "").lower().startswith("application/json"):
        return json_error(415, "unsupported_media_type", "JSON erwartet")
    # Imported here: ``ma2pi.mcp`` reads the web app's keys, so importing it while
    # ``ma2pi.web`` is still loading would be circular.
    from ...mcp.context import ToolContext
    from ...mcp.protocol import handle
    from ...mcp.registry import build_tools

    result = await handle(await request.read(), request.headers, build_tools(ToolContext(request.app)))
    if result.body is None:
        return web.Response(status=result.status)
    return web.json_response(result.body, status=result.status)


async def method_not_allowed(request: web.Request) -> web.Response:
    return web.Response(status=405, headers={"Allow": ALLOWED_METHODS})


async def no_oauth(request: web.Request) -> web.Response:
    """Clients look for OAuth metadata after a 401; the SPA catch-all must not answer with HTML."""

    return json_error(404, "not_found", "Keine OAuth-Metadaten")


def register(app: web.Application) -> None:
    app.router.add_post("/mcp", post_mcp)
    app.router.add_route("*", "/mcp", method_not_allowed)
    app.router.add_route("*", "/.well-known/{tail:.*}", no_oauth)
