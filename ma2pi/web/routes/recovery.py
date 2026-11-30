"""``/api/recovery``: the rescue WiFi."""

from __future__ import annotations

from aiohttp import web

from ...recovery import RecoveryService, RecoveryValidationError
from ..deps import json_body, require
from ..errors import json_error
from ...i18n import localize_detail, request_language
from ..keys import RECOVERY_KEY


def _service(request: web.Request) -> RecoveryService:
    return require(
        request, RECOVERY_KEY, "recovery_unavailable", "Rettungs-WLAN nicht aktiv"
    )


async def get_recovery(request: web.Request) -> web.Response:
    service = _service(request)
    return web.json_response(await service.status())


async def put_recovery(request: web.Request) -> web.Response:
    service = _service(request)
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    try:
        return web.json_response(await service.save(body))
    except RecoveryValidationError as exc:
        return web.json_response(
            {"error": "validation_error", "field": exc.field, "detail": localize_detail(exc.message, request_language.get(), "validation_error")},
            status=422,
        )
    except Exception as exc:
        return json_error(500, "recovery_failed", str(exc))


def register(app: web.Application) -> None:
    app.router.add_get("/api/recovery", get_recovery)
    app.router.add_put("/api/recovery", put_recovery)
