"""``GET /api/config/schema``: the published field catalog."""

from __future__ import annotations

import json
import os
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from ma2pi.config.catalog import CATALOG, catalog_payload
from ma2pi.web import create_app


async def _client(config) -> TestClient:
    client = TestClient(TestServer(create_app(config, dist_dir=Path("/nonexistent"))))
    await client.start_server()
    return client


async def test_schema_matches_the_catalog_and_lists_every_field_once(config):
    client = await _client(config)
    try:
        response = await client.get("/api/config/schema")
        assert response.status == 200
        body = await response.json()
        assert body == json.loads(json.dumps(catalog_payload()))
        paths = [entry["path"] for entry in body["fields"]]
        assert len(paths) == len(set(paths)) == len(CATALOG)
        for entry in body["fields"]:
            assert {"path", "group", "scope", "type", "default", "label", "help"} <= set(entry)
    finally:
        await client.close()


async def test_schema_never_contains_secrets(make_config):
    config = make_config(
        lambda data: data["web"].update({"pin_enabled": True, "pin": "246810"})
    )
    client = await _client(config)
    try:
        # With the gate on, the schema needs a session like every API call.
        denied = await client.get("/api/config/schema")
        assert denied.status == 401
        login = await client.post(
            "/api/auth/login", json={"pin": "246810"}, headers={"X-Ma2pi-Request": "1"}
        )
        assert login.status == 200
        text = await (await client.get("/api/config/schema")).text()
        for forbidden in ("246810", "password", "web.pin\"", "secret", "exceptions"):
            assert forbidden not in text, forbidden
        paths = {entry["path"] for entry in json.loads(text)["fields"]}
        assert "web.pin" not in paths
        assert "mcp.token" not in paths
        assert not {path for path in paths if path.startswith("ma2.")}
    finally:
        await client.close()


async def test_schema_is_cacheable_with_an_etag(config):
    client = await _client(config)
    try:
        first = await client.get("/api/config/schema")
        tag = first.headers["ETag"]
        assert "max-age" in first.headers["Cache-Control"]
        assert first.headers["Vary"] == "Accept-Language"
        second = await client.get("/api/config/schema", headers={"If-None-Match": tag})
        assert second.status == 304
        assert second.headers["ETag"] == tag
        assert second.headers["Vary"] == "Accept-Language"
        other = await client.get("/api/config/schema", headers={"If-None-Match": '"x"'})
        assert other.status == 200
    finally:
        await client.close()


async def test_schema_is_independent_of_config_values(make_config):
    one = await _client(make_config())
    two = await _client(make_config(lambda data: data["led"].update({"note": 30})))
    try:
        assert await (await one.get("/api/config/schema")).text() == await (
            await two.get("/api/config/schema")
        ).text()
    finally:
        await one.close()
        await two.close()


def test_documented_examples_match_the_catalog():
    """``docs/api.md`` shows catalog entries; they must be the real ones."""

    text = (Path(__file__).resolve().parents[1] / "docs" / "api.md").read_text(encoding="utf-8")
    marker = "<!-- schema-example -->\n```json\n"
    start = text.index(marker) + len(marker)
    documented = json.loads(text[start : text.index("\n```", start)])
    by_path = {entry["path"]: entry for entry in catalog_payload()["fields"]}
    assert documented, "Beispiel fehlt"
    for entry in documented:
        assert by_path[entry["path"]] == entry, entry["path"]


def test_frontend_schema_fixture_is_the_real_catalog():
    """The web tests render the real catalog; the fixture must not drift."""

    root = Path(__file__).resolve().parents[1]
    path = root / "web" / "src" / "lib" / "settings" / "schema.fixture.json"
    expected = json.dumps(catalog_payload(), indent=2, ensure_ascii=False) + "\n"
    if os.environ.get("UPDATE_GOLDEN"):
        path.write_text(expected, encoding="utf-8")
    assert path.read_text(encoding="utf-8") == expected, (
        "schema.fixture.json veraltet: mit UPDATE_GOLDEN=1 pytest tests/test_config_schema_api.py neu erzeugen"
    )
