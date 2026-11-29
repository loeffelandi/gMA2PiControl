"""``/api/backups``: list, create and restore config backups."""

from __future__ import annotations

from aiohttp import web

from ...config import ConfigError
from ...config_store import BackupError, ConfigWriteError
from ...runtime import ApplyBusy
from ..deps import require_store
from ..errors import json_error
from ..keys import BUS_KEY, PIN_SESSIONS_KEY


async def backups(request: web.Request) -> web.Response:
    store = require_store(request)
    return web.json_response({"backups": store.backups()})


async def create_backup(request: web.Request) -> web.Response:
    store = require_store(request)
    try:
        entry = store.create_backup()
    except (ConfigWriteError, OSError) as exc:
        return json_error(500, "backup_failed", str(exc))
    request.app[BUS_KEY].publish({"type": "backup", "data": entry})
    return web.json_response(entry, status=201)


async def restore_backup(request: web.Request) -> web.Response:
    store = require_store(request)
    bus = request.app[BUS_KEY]
    backup_id = request.match_info["backup_id"]
    old_pin = (store.config.web.pin_enabled, store.config.web.pin)
    try:
        restored = await store.restore(backup_id)
    except ApplyBusy as exc:
        return json_error(409, "apply_busy", str(exc))
    except (BackupError, ConfigError) as exc:
        return json_error(422, "invalid_backup", str(exc))
    except (ConfigWriteError, OSError) as exc:
        return json_error(500, "restore_failed", str(exc))
    if (restored.web.pin_enabled, restored.web.pin) != old_pin:
        request.app[PIN_SESSIONS_KEY].clear()
        bus.close_all()
    bus.publish(
        {
            "type": "backup_restored",
            "data": {"id": backup_id, "generation": store.generation},
        }
    )
    return web.json_response(
        {
            "ok": True,
            "id": backup_id,
            "generation": store.generation,
            "ma2": {
                "host": restored.ma2.host,
                "port": restored.ma2.port,
                "path": restored.ma2.path,
                "username": restored.ma2.username,
            },
        }
    )


def register(app: web.Application) -> None:
    app.router.add_get("/api/backups", backups)
    app.router.add_post("/api/backups", create_backup)
    app.router.add_post("/api/backups/{backup_id}/restore", restore_backup)
