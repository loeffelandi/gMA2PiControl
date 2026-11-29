"""``/api/learn/*``: learn a physical input for a mapping field."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from aiohttp import web

from ...learn import LearnBusy
from ..deps import json_body, require
from ..errors import json_error
from ..keys import BUS_KEY, LEARN_KEY


def learn_event(result) -> dict[str, Any]:
    """Convert a learn result into the WebSocket event payload."""

    return {"type": "learn", "data": asdict(result)}


def _manager(request: web.Request):
    return require(request, LEARN_KEY, "learn_unavailable", "Learn-Modus nicht aktiv")


async def learn_start(request: web.Request) -> web.Response:
    learn = _manager(request)
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    try:
        result = learn.start(body.get("kind"), device=body.get("device"))
    except LearnBusy as exc:
        return json_error(409, "learn_busy", str(exc))
    except (ValueError, TypeError) as exc:
        return json_error(422, "invalid_learn_request", str(exc))
    event = learn_event(result)
    request.app[BUS_KEY].publish(event)
    return web.json_response(event["data"])


async def learn_cancel(request: web.Request) -> web.Response:
    learn = _manager(request)
    result = learn.cancel()
    if result is not None:
        request.app[BUS_KEY].publish(learn_event(result))
    return web.json_response(
        {
            "cancelled": result is not None,
            "learn": learn_event(result)["data"] if result is not None else None,
        }
    )


def register(app: web.Application) -> None:
    app.router.add_post("/api/learn/start", learn_start)
    app.router.add_post("/api/learn/cancel", learn_cancel)
