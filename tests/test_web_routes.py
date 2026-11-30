"""Characterization of the web routes (change ``modularize-backend-packages``).

The route table and the answers of store-dependent routes without a config
store are pinned, so splitting ``ma2pi/web`` cannot drop a route or change an
error response.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from ma2pi.web import create_app

GOLDEN = Path(__file__).resolve().parent / "golden" / "web_routes.txt"


def _build(config, tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html></html>")
    return create_app(config, dist_dir=dist)


def _table(app) -> list[str]:
    return sorted(
        f"{route.method} {route.resource.canonical}" for route in app.router.routes()
    )


def test_route_table_is_unchanged(config, tmp_path) -> None:
    app = _build(config, tmp_path)
    table = _table(app)
    if os.environ.get("UPDATE_GOLDEN") == "1":
        GOLDEN.write_text("\n".join(table) + "\n")
    assert table == GOLDEN.read_text().splitlines()


def test_static_routes_come_last(config, tmp_path) -> None:
    app = _build(config, tmp_path)
    canonical = [route.resource.canonical for route in app.router.routes()]
    # GET and HEAD of "/" and of the catch-all; nothing registered after them.
    assert set(canonical[-4:]) == {"/", "/{tail}"}


#: ``(method, path, body)`` of every route that needs the config store.
STORE_ROUTES = [
    ("GET", "/api/config", None),
    ("PUT", "/api/config", {}),
    ("POST", "/api/config/validate", {}),
    ("POST", "/api/test-connection", {}),
    ("GET", "/api/backups", None),
    ("POST", "/api/backups", {}),
    ("POST", "/api/backups/abc/restore", {}),
    ("GET", "/api/scenarios", None),
    ("POST", "/api/scenarios", {"id": "show", "title": "Show"}),
    ("PATCH", "/api/scenarios/show", {"title": "Abend"}),
    ("DELETE", "/api/scenarios/show", {}),
    ("POST", "/api/scenarios/standard/restore", {}),
    ("POST", "/api/scenarios/convert", {}),
]


@pytest.mark.parametrize(("method", "path", "body"), STORE_ROUTES)
async def test_store_routes_without_store_answer_503(config, tmp_path, method, path, body) -> None:
    client = TestClient(TestServer(_build(config, tmp_path)))
    await client.start_server()
    try:
        response = await client.request(
            method,
            path,
            json=body,
            headers={"X-Ma2pi-Request": "1"} if method != "GET" else {},
        )
        assert response.status == 503
        assert response.headers["Content-Type"] == "application/json; charset=utf-8"
        assert await response.text() == json.dumps(
            {"error": "config_store_unavailable", "detail": "Kein Config-Store aktiv"}
        )
    finally:
        await client.close()


async def test_device_learn_finish_without_store_answers_503(config, tmp_path) -> None:
    class Manager:
        def peek(self):
            return "dev", 1, {60: "button.1"}

        def clear(self) -> None:
            pass

    app = create_app(
        config,
        dist_dir=tmp_path,
        device_learn_manager=Manager(),
    )
    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        response = await client.post(
            "/api/device-learn/finish", json={}, headers={"X-Ma2pi-Request": "1"}
        )
        assert response.status == 503
        assert await response.json() == {
            "error": "config_store_unavailable",
            "detail": "Kein Config-Store aktiv",
        }
    finally:
        await client.close()
