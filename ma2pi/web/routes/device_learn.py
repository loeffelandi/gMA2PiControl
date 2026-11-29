"""``/api/device-learn/*``: guided note learning for a device bank."""

from __future__ import annotations

from aiohttp import web

from ...device_learn import (
    DeviceLearnConflict,
    DeviceLearnError,
    DeviceLearnStale,
    build_bank_patch,
    check_bind,
)
from ...runtime import ApplyBusy
from ..deps import json_body, require, require_store
from ..errors import apply_error, json_error
from ..keys import BUS_KEY, DEVICE_LEARN_KEY, DEVICE_LEARN_LOCK_KEY


def _manager(request: web.Request):
    return require(
        request, DEVICE_LEARN_KEY, "device_learn_unavailable", "Learn-Modus nicht aktiv"
    )


async def device_learn_state(request: web.Request) -> web.Response:
    manager = _manager(request)
    try:
        return web.json_response(manager.status())
    except DeviceLearnError:
        return web.json_response({"active": False})


async def device_learn_start(request: web.Request) -> web.Response:
    manager = _manager(request)
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Körper erwartet")
    try:
        bank = int(body.get("bank"))
        control = body.get("control")
        result = manager.start(
            str(body.get("device")),
            bank,
            str(control) if control is not None else None,
        )
    except DeviceLearnError as exc:
        message = str(exc)
        status = 409 if "bereits" in message else 422
        return json_error(status, "device_learn_failed", message)
    except (TypeError, ValueError):
        return json_error(422, "invalid_learn_request", "bank muss eine Zahl sein")
    request.app[BUS_KEY].publish({"type": "device_learn", "data": result})
    return web.json_response(result)


async def device_learn_skip(request: web.Request) -> web.Response:
    manager = _manager(request)
    try:
        result = manager.skip()
    except DeviceLearnError as exc:
        return json_error(409, "device_learn_inactive", str(exc))
    request.app[BUS_KEY].publish({"type": "device_learn", "data": result})
    return web.json_response(result)


async def device_learn_cancel(request: web.Request) -> web.Response:
    manager = _manager(request)
    result = manager.cancel()
    if result is not None:
        request.app[BUS_KEY].publish(
            {"type": "device_learn", "data": {"active": False, "cancelled": True}}
        )
    return web.json_response({"cancelled": result is not None, "learn": result})


async def device_learn_finish(request: web.Request) -> web.Response:
    manager = _manager(request)
    bus = request.app[BUS_KEY]
    async with request.app[DEVICE_LEARN_LOCK_KEY]:
        try:
            device, bank, captured = manager.peek()
        except DeviceLearnError as exc:
            return json_error(409, "device_learn_inactive", str(exc))
        if not captured:
            manager.clear()
            bus.publish({"type": "device_learn", "data": {"active": False}})
            return web.json_response({"saved": False, "device": device, "bank": bank})
        store = require_store(request)
        try:
            _, patch = build_bank_patch(store.config, device, bank, captured)
        except DeviceLearnStale as exc:
            manager.clear()
            return json_error(409, "device_learn_stale", str(exc))
        except DeviceLearnConflict as exc:
            return json_error(409, "device_learn_conflict", str(exc))
        try:
            updated = await store.apply(patch)
        except ApplyBusy as exc:
            return json_error(409, "apply_busy", str(exc))
        except Exception as exc:
            return apply_error(exc)
        manager.set_config(updated)
        manager.clear()
        bus.publish({"type": "device_learn", "data": {"active": False, "saved": True}})
        bus.publish({"type": "config", "data": {"generation": store.generation}})
        return web.json_response(
            {
                "saved": True,
                "device": device,
                "bank": bank,
                "generation": store.generation,
                "notes": [
                    {"note": note, "control": control}
                    for note, control in sorted(captured.items())
                ],
            }
        )


def _int_field(body: dict, name: str) -> int:
    value = body.get(name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} muss eine Zahl sein")
    return value


async def device_learn_bind(request: web.Request) -> web.Response:
    """Bind one captured note to a control without a guided session."""

    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Körper erwartet")
    device = body.get("device")
    control = body.get("control")
    if not isinstance(device, str) or not isinstance(control, str):
        return json_error(
            422, "invalid_learn_request", "device und control müssen Texte sein"
        )
    try:
        bank = _int_field(body, "bank")
        channel = _int_field(body, "channel")
        note = _int_field(body, "note")
    except ValueError as exc:
        return json_error(422, "invalid_learn_request", str(exc))
    store = require_store(request)
    manager = request.app.get(DEVICE_LEARN_KEY)
    bus = request.app[BUS_KEY]
    async with request.app[DEVICE_LEARN_LOCK_KEY]:
        try:
            check_bind(store.config, device, bank, control, channel, note)
            _, patch = build_bank_patch(store.config, device, bank, {note: control})
        except DeviceLearnConflict as exc:
            return json_error(409, "device_learn_conflict", str(exc))
        except DeviceLearnError as exc:
            return json_error(422, "device_learn_failed", str(exc))
        try:
            updated = await store.apply(patch)
        except ApplyBusy as exc:
            return json_error(409, "apply_busy", str(exc))
        except Exception as exc:
            return apply_error(exc)
        if manager is not None:
            manager.set_config(updated)
        bus.publish({"type": "config", "data": {"generation": store.generation}})
        return web.json_response(
            {
                "saved": True,
                "device": device,
                "bank": bank,
                "control": control,
                "channel": channel,
                "note": note,
                "generation": store.generation,
            }
        )


def register(app: web.Application) -> None:
    app.router.add_get("/api/device-learn", device_learn_state)
    app.router.add_post("/api/device-learn/start", device_learn_start)
    app.router.add_post("/api/device-learn/skip", device_learn_skip)
    app.router.add_post("/api/device-learn/cancel", device_learn_cancel)
    app.router.add_post("/api/device-learn/finish", device_learn_finish)
    app.router.add_post("/api/device-learn/bind", device_learn_bind)
