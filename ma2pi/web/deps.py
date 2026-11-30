"""Helpers the routes and middleware share: services, bodies, ETags, paths."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, TypeVar

from aiohttp import web

from ..config import AppConfig
from ..i18n import localize_detail, request_language
from ..runtime import ConfigStore
from .keys import CONFIG_KEY, CONFIG_STORE_KEY

T = TypeVar("T")

#: Default location of the built SPA, relative to the repository root.
DEFAULT_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


def resolve_default_dist() -> Path:
    """Locate ``web/dist`` across repo checkouts and installed wheel layouts."""

    env = os.environ.get("MA2PI_WEB_DIST")
    candidates = [
        Path(env) if env else None,
        DEFAULT_DIST,
        Path.cwd() / "web" / "dist",
        Path("/opt/ma2pi/app/web/dist"),
    ]
    for candidate in candidates:
        if candidate is not None and (candidate / "index.html").is_file():
            return candidate
    return DEFAULT_DIST


def current_config(app: web.Application) -> AppConfig:
    store = app.get(CONFIG_STORE_KEY)
    return store.config if store is not None else app[CONFIG_KEY]


def require(request: web.Request, key: web.AppKey[T], error: str, detail: str) -> T:
    """The service behind ``key``, or a ``503`` with a JSON body."""

    value = request.app.get(key)
    if value is None:
        raise web.HTTPServiceUnavailable(
            text=json.dumps({"error": error, "detail": localize_detail(detail, request_language.get(), error)}),
            content_type="application/json",
        )
    return value


def require_store(request: web.Request) -> ConfigStore:
    return require(
        request, CONFIG_STORE_KEY, "config_store_unavailable", "Kein Config-Store aktiv"
    )


async def json_body(request: web.Request) -> dict[str, Any] | None:
    try:
        value = await request.json()
    except Exception:
        return None
    return value if isinstance(value, dict) else None


def etag(generation: int) -> str:
    return f'"{generation}"'


def parse_etag(value: str) -> int | None:
    """Parse an ``If-Match`` value such as ``"3"`` into a generation."""

    text = value.strip()
    if text.startswith("W/"):
        text = text[2:]
    text = text.strip('"')
    return int(text) if text.isdigit() else None


def local_ip(request: web.Request) -> str | None:
    transport = request.transport
    if transport is None:
        return None
    sockname = transport.get_extra_info("sockname")
    if isinstance(sockname, tuple) and sockname:
        return str(sockname[0])
    return None


def ui_build(dist: Path) -> str:
    """Return a build stamp derived from the bundle, or ``"missing"``."""
    index = dist / "index.html"
    try:
        stat = index.stat()
    except OSError:
        return "missing"
    return f"{int(stat.st_mtime)}-{stat.st_size}"
