"""What the MCP tools may reach: the web application's services, read through its keys."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from aiohttp import web

from ..config import AppConfig
from ..runtime import ConfigStore
from ..web.deps import current_config
from ..web.events import EventBus
from ..web.keys import (
    BUS_KEY,
    CONFIG_STORE_KEY,
    DEVICES_PROVIDER_KEY,
    GRAPH_WATCH_KEY,
    STATUS_PROVIDER_KEY,
)
from .protocol import ToolError


@dataclass(frozen=True, slots=True)
class ToolContext:
    """Services of the running daemon; tools never import the web routes' state themselves."""

    app: web.Application

    @property
    def config(self) -> AppConfig:
        return current_config(self.app)

    @property
    def store(self) -> ConfigStore:
        store = self.app.get(CONFIG_STORE_KEY)
        if store is None:
            raise ToolError("Der Daemon läuft ohne Konfigurationsspeicher.")
        return store

    @property
    def bus(self) -> EventBus:
        return self.app[BUS_KEY]

    @property
    def generation(self) -> int:
        store = self.app.get(CONFIG_STORE_KEY)
        return store.generation if store is not None else 0

    @property
    def status_provider(self) -> Callable[[], dict[str, Any]]:
        provider = self.app.get(STATUS_PROVIDER_KEY)
        if provider is None:
            raise ToolError("Der Status ist ohne laufenden Daemon nicht verfügbar.")
        return provider

    @property
    def devices_provider(self) -> Callable[[], list[dict[str, Any]]]:
        provider = self.app.get(DEVICES_PROVIDER_KEY)
        if provider is None:
            raise ToolError("Die Geräteliste ist ohne laufenden Daemon nicht verfügbar.")
        return provider

    @property
    def graph_watch(self) -> Any | None:
        return self.app.get(GRAPH_WATCH_KEY)
