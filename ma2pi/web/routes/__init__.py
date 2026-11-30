"""Route modules; each exposes ``register(app)``."""

from __future__ import annotations

from aiohttp import web

from . import (
    auth,
    backups,
    config,
    device_learn,
    devices,
    graph,
    learn,
    mcp,
    midi_remote,
    network,
    power,
    recovery,
    scenarios,
    static,
    system,
)


def register_routes(app: web.Application) -> None:
    """Add every route.  The SPA catch-all goes last so it never shadows the API."""

    system.register_health(app)
    auth.register(app)
    system.register_status(app)
    config.register(app)
    scenarios.register(app)
    devices.register(app)
    graph.register(app)
    learn.register(app)
    device_learn.register(app)
    backups.register(app)
    network.register(app)
    recovery.register(app)
    power.register(app)
    midi_remote.register(app)
    mcp.register(app)
    static.register(app)
