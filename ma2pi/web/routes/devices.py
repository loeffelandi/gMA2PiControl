"""``/api/devices``: the input devices the daemon sees."""

from __future__ import annotations

import asyncio

from aiohttp import web

from ..deps import current_config
from ..devices import detect_devices
from ..keys import DEVICES_PROVIDER_KEY


async def devices(request: web.Request) -> web.Response:
    provider = request.app.get(DEVICES_PROVIDER_KEY)
    if provider is not None:
        return web.json_response({"devices": provider()})
    config = current_config(request.app)
    summary = await asyncio.to_thread(detect_devices, config)
    return web.json_response({"devices": summary})


def register(app: web.Application) -> None:
    app.router.add_get("/api/devices", devices)
