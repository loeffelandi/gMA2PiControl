"""``/api/network``: static IP changes with confirm-or-rollback."""

from __future__ import annotations

from aiohttp import web

from ...network import NetworkService
from ..deps import json_body, local_ip, require
from ..errors import json_error, network_error
from ..keys import NETWORK_KEY


def _service(request: web.Request) -> NetworkService:
    return require(
        request, NETWORK_KEY, "network_unavailable", "Netzwerkverwaltung nicht aktiv"
    )


async def get_network(request: web.Request) -> web.Response:
    service = _service(request)
    return web.json_response(await service.status(local_ip=local_ip(request)))


async def validate_network(request: web.Request) -> web.Response:
    service = _service(request)
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    try:
        return web.json_response(await service.validate(body))
    except Exception as exc:
        return network_error(exc)


async def apply_network(request: web.Request) -> web.Response:
    service = _service(request)
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    try:
        pending = await service.apply(body)
    except Exception as exc:
        return network_error(exc)
    return web.json_response(
        {"pending": pending.to_api(), "target_url": pending.target_url}, status=202
    )


async def confirm_network(request: web.Request) -> web.Response:
    service = _service(request)
    try:
        return web.json_response(await service.confirm(local_ip=local_ip(request)))
    except Exception as exc:
        return network_error(exc)


async def rollback_network(request: web.Request) -> web.Response:
    service = _service(request)
    try:
        return web.json_response(await service.rollback(local_ip=local_ip(request)))
    except Exception as exc:
        return network_error(exc)


def register(app: web.Application) -> None:
    app.router.add_get("/api/network", get_network)
    app.router.add_post("/api/network/validate", validate_network)
    app.router.add_put("/api/network", apply_network)
    app.router.add_post("/api/network/confirm", confirm_network)
    app.router.add_post("/api/network/rollback", rollback_network)
