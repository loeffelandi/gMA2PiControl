"""Embedded configuration UI: HTTP server, JSON API and static SPA.

The server runs inside the daemon's asyncio loop.  It serves the built Svelte
bundle from ``web/dist`` and the JSON API under ``/api``.  No external asset is
loaded at runtime.

Layout: ``keys`` (typed app keys), ``middleware``, ``sessions`` (PIN),
``errors`` and ``deps`` (shared helpers) and ``routes/`` (one module per API
area).  This module only wires them together and keeps the public names.
"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any, Callable

from aiohttp import web

from ..config import AppConfig
from ..learn import LearnManager
from ..midi_remote_service import MidiRemoteService
from ..network import NetworkService
from ..power import PowerService
from ..recovery import RecoveryService
from ..runtime import ConfigStore
from .deps import resolve_default_dist
from .events import EventBus
from .presence import WiringPresence
from .keys import (
    BUS_KEY,
    CONFIG_KEY,
    CONFIG_STORE_KEY,
    DEVICE_LEARN_KEY,
    DEVICE_LEARN_LOCK_KEY,
    DEVICES_PROVIDER_KEY,
    DIST_KEY,
    LEARN_KEY,
    GRAPH_WATCH_KEY,
    MIDI_REMOTE_KEY,
    NETWORK_KEY,
    PIN_COOKIE,
    PIN_SESSIONS_KEY,
    POWER_KEY,
    PRESENCE_KEY,
    PUBLIC_API_PATHS,
    RECOVERY_KEY,
    STATUS_PROVIDER_KEY,
)
from .middleware import (
    REQUEST_HEADER,
    WRITE_METHODS,
    host_origin_guard,
    language_middleware,
    no_cors,
    pin_guard,
    request_guard,
)
from .routes import register_routes
from .routes.learn import learn_event
from .routes.system import API_VERSION
from .serialize import redacted_config
from .sessions import (
    INITIAL_LOCKOUT,
    MAX_FREE_FAILURES,
    MAX_LOCKOUT,
    SESSION_TTL,
    PinSessions,
)

__all__ = [
    "API_VERSION",
    "BUS_KEY",
    "CONFIG_KEY",
    "CONFIG_STORE_KEY",
    "DEVICE_LEARN_KEY",
    "DIST_KEY",
    "INITIAL_LOCKOUT",
    "LEARN_KEY",
    "MAX_FREE_FAILURES",
    "MAX_LOCKOUT",
    "MIDI_REMOTE_KEY",
    "NETWORK_KEY",
    "PIN_COOKIE",
    "PIN_SESSIONS_KEY",
    "POWER_KEY",
    "PRESENCE_KEY",
    "PUBLIC_API_PATHS",
    "PinSessions",
    "RECOVERY_KEY",
    "REQUEST_HEADER",
    "SESSION_TTL",
    "WRITE_METHODS",
    "create_app",
    "host_origin_guard",
    "learn_event",
    "no_cors",
    "pin_guard",
    "redacted_config",
    "request_guard",
]


def create_app(
    config: AppConfig,
    *,
    dist_dir: Path | str | None = None,
    status_provider: Callable[[], dict[str, Any]] | None = None,
    config_store: ConfigStore | None = None,
    devices_provider: Callable[[], list[dict[str, Any]]] | None = None,
    learn_manager: LearnManager | None = None,
    device_learn_manager: Any | None = None,
    network_service: NetworkService | None = None,
    recovery_service: RecoveryService | None = None,
    power_service: PowerService | None = None,
    midi_remote_service: MidiRemoteService | None = None,
    graph_watch: Any | None = None,
    pin_clock: Callable[[], float] = time.monotonic,
    event_queue_size: int | None = None,
) -> web.Application:
    """Build the aiohttp application for the configuration UI."""
    dist = Path(dist_dir) if dist_dir is not None else resolve_default_dist()

    app = web.Application(
        middlewares=[language_middleware, no_cors, host_origin_guard, pin_guard, request_guard]
    )
    bus = EventBus(queue_size=event_queue_size) if event_queue_size else EventBus()
    app[CONFIG_KEY] = config
    app[DIST_KEY] = dist
    app[BUS_KEY] = bus
    app[PRESENCE_KEY] = WiringPresence()
    app[PIN_SESSIONS_KEY] = PinSessions(clock=pin_clock)
    app[DEVICE_LEARN_LOCK_KEY] = asyncio.Lock()
    optional: list[tuple[Any, Any]] = [
        (STATUS_PROVIDER_KEY, status_provider),
        (DEVICES_PROVIDER_KEY, devices_provider),
        (CONFIG_STORE_KEY, config_store),
        (LEARN_KEY, learn_manager),
        (DEVICE_LEARN_KEY, device_learn_manager),
        (NETWORK_KEY, network_service),
        (RECOVERY_KEY, recovery_service),
        (POWER_KEY, power_service),
        (MIDI_REMOTE_KEY, midi_remote_service),
        (GRAPH_WATCH_KEY, graph_watch),
    ]
    for key, value in optional:
        if value is not None:
            app[key] = value
    # Services that report progress to the event stream publish through the bus.
    for service in (network_service, recovery_service):
        if service is not None and service.publish is None:
            service.publish = bus.publish
    if graph_watch is not None and graph_watch.publish is None:
        graph_watch.publish = bus.publish
    register_routes(app)
    return app
