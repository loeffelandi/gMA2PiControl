"""``/api/scenarios``: list, copy, title, delete, convert, restore standard."""

from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiohttp import web

from ...config import ConfigError
from ...config_store import (
    convert_to_scenarios,
    create_scenario,
    delete_scenario,
    restore_standard,
    scenario_state,
    set_scenario_title,
)
from ...runtime import ApplyBusy
from ..deps import etag, json_body, require_store
from ..errors import apply_error, json_error
from ..keys import BUS_KEY

Write = Callable[[Any], Awaitable[dict[str, Any]]]


def _text(body: dict[str, Any], name: str) -> str:
    value = body.get(name)
    if not isinstance(value, str):
        raise ConfigError(name, "muss eine Zeichenkette sein")
    return value


async def _write(
    request: web.Request, action: Write, *, status: int = 200
) -> web.Response:
    store = require_store(request)
    try:
        body = await action(store)
    except ApplyBusy as exc:
        return json_error(409, "apply_busy", str(exc))
    except Exception as exc:
        return apply_error(exc)
    request.app[BUS_KEY].publish(
        {"type": "config", "data": {"generation": store.generation}}
    )
    response = web.json_response(body, status=status)
    response.headers["ETag"] = etag(store.generation)
    return response


async def get_scenarios(request: web.Request) -> web.Response:
    store = require_store(request)
    response = web.json_response(scenario_state(store.config, store.generation))
    response.headers["ETag"] = etag(store.generation)
    return response


async def post_scenarios(request: web.Request) -> web.Response:
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    copy_from = body.get("copy_from")
    if copy_from is not None and not isinstance(copy_from, str):
        return apply_error(ConfigError("copy_from", "muss eine Zeichenkette sein"))

    async def run(store):
        return await create_scenario(store, _text(body, "id"), _text(body, "title"), copy_from)

    return await _write(request, run, status=201)


async def patch_scenario(request: web.Request) -> web.Response:
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    scenario_id = request.match_info["scenario_id"]

    async def run(store):
        return await set_scenario_title(store, scenario_id, _text(body, "title"))

    return await _write(request, run)


async def delete_scenario_route(request: web.Request) -> web.Response:
    scenario_id = request.match_info["scenario_id"]

    async def run(store):
        return await delete_scenario(store, scenario_id)

    return await _write(request, run)


async def restore_standard_route(request: web.Request) -> web.Response:
    return await _write(request, restore_standard)


async def convert_scenarios(request: web.Request) -> web.Response:
    return await _write(request, convert_to_scenarios)


def register(app: web.Application) -> None:
    app.router.add_get("/api/scenarios", get_scenarios)
    app.router.add_post("/api/scenarios", post_scenarios)
    app.router.add_post("/api/scenarios/convert", convert_scenarios)
    app.router.add_post("/api/scenarios/standard/restore", restore_standard_route)
    app.router.add_patch("/api/scenarios/{scenario_id}", patch_scenario)
    app.router.add_delete("/api/scenarios/{scenario_id}", delete_scenario_route)
