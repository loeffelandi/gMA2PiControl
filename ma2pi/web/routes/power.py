"""``/api/power``: status and shutdown from the web UI."""

from __future__ import annotations

from aiohttp import web

from ...power import (
    PowerDisabled,
    PowerError,
    PowerService,
    PowerUnavailable,
    ShutdownPending,
)
from ..deps import json_body, require
from ..errors import json_error
from ..keys import POWER_KEY


def _service(request: web.Request) -> PowerService:
    return require(request, POWER_KEY, "power_unavailable", "Ausschalten nicht aktiv")


async def get_power(request: web.Request) -> web.Response:
    service = _service(request)
    return web.json_response(service.status())


async def power_shutdown(request: web.Request) -> web.Response:
    service = _service(request)
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    if body.get("confirm") is not True:
        return json_error(422, "confirmation_required", "confirm: true erforderlich")
    try:
        await service.shutdown("Web-Oberfläche")
    except PowerDisabled as exc:
        return json_error(403, "power_disabled", str(exc))
    except PowerUnavailable as exc:
        return json_error(503, "power_unavailable", str(exc))
    except ShutdownPending as exc:
        return json_error(409, "shutdown_pending", str(exc))
    except PowerError as exc:
        return json_error(500, "shutdown_failed", str(exc))
    return web.json_response(service.status(), status=202)


def register(app: web.Application) -> None:
    app.router.add_get("/api/power", get_power)
    app.router.add_post("/api/power/shutdown", power_shutdown)
