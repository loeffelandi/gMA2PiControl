"""Typed ``web.Application`` keys shared by middleware and routes."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from aiohttp import web

from ..config import AppConfig
from ..learn import LearnManager
from ..midi_remote_service import MidiRemoteService
from ..network import NetworkService
from ..power import PowerService
from ..recovery import RecoveryService
from ..runtime import ConfigStore
from .events import EventBus
from .presence import WiringPresence
from .sessions import PinSessions

CONFIG_KEY: web.AppKey[AppConfig] = web.AppKey("config", AppConfig)
CONFIG_STORE_KEY: web.AppKey[ConfigStore] = web.AppKey("config_store", ConfigStore)
LEARN_KEY: web.AppKey[LearnManager] = web.AppKey("learn", LearnManager)
DEVICE_LEARN_KEY: web.AppKey[Any] = web.AppKey("device_learn", Any)
DEVICE_LEARN_LOCK_KEY: web.AppKey[asyncio.Lock] = web.AppKey(
    "device_learn_lock", asyncio.Lock
)
NETWORK_KEY: web.AppKey[NetworkService] = web.AppKey("network", NetworkService)
RECOVERY_KEY: web.AppKey[RecoveryService] = web.AppKey("recovery", RecoveryService)
POWER_KEY: web.AppKey[PowerService] = web.AppKey("power", PowerService)
MIDI_REMOTE_KEY: web.AppKey[MidiRemoteService] = web.AppKey(
    "midi_remote", MidiRemoteService
)
#: ``GraphWatch``; absent without a daemon.
GRAPH_WATCH_KEY: web.AppKey[Any] = web.AppKey("graph_watch", Any)
DIST_KEY: web.AppKey[Path] = web.AppKey("dist_dir", Path)
BUS_KEY: web.AppKey[EventBus] = web.AppKey("bus", EventBus)
PRESENCE_KEY: web.AppKey[WiringPresence] = web.AppKey("wiring_presence", WiringPresence)
PIN_SESSIONS_KEY: web.AppKey[PinSessions] = web.AppKey("pin_sessions", PinSessions)
#: ``Callable[[], dict]`` returning the status payload; absent without a daemon.
STATUS_PROVIDER_KEY: web.AppKey[Any] = web.AppKey("status_provider", Any)
#: ``Callable[[], list[dict]]`` returning the device summary; absent without a daemon.
DEVICES_PROVIDER_KEY: web.AppKey[Any] = web.AppKey("devices_provider", Any)

PIN_COOKIE = "ma2pi_pin"
PUBLIC_API_PATHS = frozenset(
    {"/api/health", "/api/version", "/api/auth/status", "/api/auth/login"}
)
