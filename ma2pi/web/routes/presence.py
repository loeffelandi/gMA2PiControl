"""``POST /api/wiring/presence``: a browser checks in on the graph it has open."""

from __future__ import annotations

from typing import Any

from aiohttp import web

from ..deps import json_body
from ..errors import json_error
from ..keys import BUS_KEY, PRESENCE_KEY
from ..presence import MCP_ID, PresenceError, Touch, WiringPresence


def _name(value: Any) -> str:
    if not isinstance(value, str):
        return "Browser"
    cleaned = " ".join("".join(char for char in value if char.isprintable()).split())
    return cleaned[:40] or "Browser"


_WRITTEN_MAX = 2000


def _touch(value: Any) -> Touch | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise PresenceError("touch: Knoten oder Leitung erwartet")
    kind = value.get("kind")
    touched = value.get("id")
    if kind not in {"node", "wire"} or not isinstance(touched, str) or not touched or len(touched) > 128:
        raise PresenceError("touch: Knoten oder Leitung erwartet")
    return Touch(kind, touched)


def _written(value: Any) -> tuple[Touch, ...]:
    if not isinstance(value, list) or len(value) > _WRITTEN_MAX:
        raise PresenceError("written: Knoten oder Leitung erwartet")
    pieces: list[Touch] = []
    for item in value:
        parsed = _touch(item)
        if parsed is None:
            raise PresenceError("written: Knoten oder Leitung erwartet")
        pieces.append(parsed)
    return tuple(pieces)


async def post_presence(request: web.Request) -> web.Response:
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    session_id = body.get("id")
    if isinstance(session_id, str) and (session_id == MCP_ID or session_id.startswith("mcp")):
        return json_error(422, "invalid_presence", "id: diese Kennung ist reserviert")
    graph = body.get("graph", "")
    if graph is None:
        graph = ""
    presence: WiringPresence = request.app[PRESENCE_KEY]
    try:
        session = presence.beat(
            session_id=session_id,
            name=_name(body.get("name")),
            graph=graph,
            touch=_touch(body.get("touch")),
            written=_written(body["written"]) if "written" in body else None,
        )
    except PresenceError as exc:
        return json_error(422, "invalid_presence", str(exc))
    presence.publish(request.app[BUS_KEY])
    return web.json_response({"session": session, "sessions": presence.snapshot()})


def register(app: web.Application) -> None:
    app.router.add_post("/api/wiring/presence", post_presence)
