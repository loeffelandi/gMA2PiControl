"""The SPA: static assets and the ``index.html`` fallback."""

from __future__ import annotations

from pathlib import Path

from aiohttp import web

from ..errors import json_error
from ..keys import DIST_KEY


def register(app: web.Application) -> None:
    """Serve the SPA, falling back to ``index.html`` for client-side routes.

    Registered last: the catch-all route must not shadow the API.
    """
    dist: Path = app[DIST_KEY]
    index = dist / "index.html"
    root = dist.resolve()

    async def spa(request: web.Request) -> web.StreamResponse:
        if not index.is_file():
            return json_error(
                503,
                "ui_not_built",
                "web/dist fehlt; 'npm ci && npm run build' im Ordner web/ ausführen",
            )
        requested = (root / request.path.lstrip("/")).resolve()
        if requested.is_file() and requested.is_relative_to(root):
            return web.FileResponse(requested)
        return web.FileResponse(index)

    assets = dist / "assets"
    if assets.is_dir():
        app.router.add_static("/assets/", assets, name="assets")

    app.router.add_get("/", spa)
    app.router.add_get("/{tail:.*}", spa)
