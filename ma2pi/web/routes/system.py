"""``/api/health``, ``/api/version``, ``/api/status`` and the event stream."""

from __future__ import annotations

from aiohttp import web

from ... import __version__
from ..deps import ui_build
from ..events import events_handler
from ..keys import BUS_KEY, DIST_KEY, PRESENCE_KEY, STATUS_PROVIDER_KEY

#: Bumped when the JSON API changes incompatibly.
API_VERSION = "1"


async def health(_: web.Request) -> web.Response:
    return web.json_response({"status": "ok"})


async def version(request: web.Request) -> web.Response:
    return web.json_response(
        {
            "api": API_VERSION,
            "package": __version__,
            "ui": ui_build(request.app[DIST_KEY]),
        }
    )


async def status(request: web.Request) -> web.Response:
    provider = request.app.get(STATUS_PROVIDER_KEY)
    if provider is None:
        return web.json_response({"api": API_VERSION, "runtime": "unavailable"})
    return web.json_response(provider())


async def events(request: web.Request) -> web.WebSocketResponse:
    provider = request.app.get(STATUS_PROVIDER_KEY)
    initial: list[dict] = [{"type": "status", "data": provider() if provider else None}]
    sessions = request.app[PRESENCE_KEY].snapshot()
    if sessions:
        initial.append({"type": "presence", "data": {"sessions": sessions}})
    return await events_handler(request, request.app[BUS_KEY], initial=initial)


def register_health(app: web.Application) -> None:
    app.router.add_get("/api/health", health)
    app.router.add_get("/api/version", version)


def register_status(app: web.Application) -> None:
    app.router.add_get("/api/status", status)
    app.router.add_get("/api/events", events)
