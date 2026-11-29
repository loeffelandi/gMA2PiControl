"""``/api/midi-remote/sync``: roll the MIDI remotes out on request."""

from __future__ import annotations

from aiohttp import web

from ..deps import require
from ..errors import json_error
from ..keys import MIDI_REMOTE_KEY


async def midi_remote_sync(request: web.Request) -> web.Response:
    service = require(
        request, MIDI_REMOTE_KEY, "midi_remote_unavailable", "MIDI-Remote-Dienst nicht aktiv"
    )
    status = service.status()
    if not status.get("enabled"):
        return json_error(409, "midi_remote_disabled", "MIDI-Remotes sind nicht aktiv")
    mode = (status.get("sync") or {}).get("mode")
    if mode == "off":
        return json_error(409, "midi_remote_sync_off", "MIDI-Remote-Abgleich ist aus")
    service.request_sync()
    return web.json_response(service.status(), status=202)


def register(app: web.Application) -> None:
    app.router.add_post("/api/midi-remote/sync", midi_remote_sync)
