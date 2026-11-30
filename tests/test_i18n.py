"""Accept-Language for catalogs and error details."""

from __future__ import annotations

from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from ma2pi.config.catalog import catalog_payload
from ma2pi.i18n import localize_detail, negotiate
from ma2pi.i18n_en import ENGLISH, ERROR_CODE_EN
from ma2pi.web import create_app
from ma2pi.web.routes.graph import nodes_payload


def test_negotiate_uses_header_order_and_ignores_quality():
    assert negotiate(None) == "de"
    assert negotiate("") == "de"
    assert negotiate("en") == "en"
    assert negotiate("en-GB,de;q=0.8") == "en"
    assert negotiate("fr, en;q=0.5") == "en"
    assert negotiate("fr, it") == "de"
    assert negotiate("de-AT,en;q=0.9") == "de"


def _covered(text: str) -> bool:
    if text in ENGLISH:
        return True
    for german in ENGLISH:
        if "{n}" not in german:
            continue
        prefix, _, suffix = german.partition("{n}")
        if text.startswith(prefix) and text.endswith(suffix):
            middle = text[len(prefix) : len(text) - len(suffix) if suffix else None]
            if middle.isdigit():
                return True
    return False


def _labels(value, found: list[tuple[str, str]]):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ("label", "help") and isinstance(item, str) and item:
                found.append((key, item))
            else:
                _labels(item, found)
    elif isinstance(value, list):
        for item in value:
            _labels(item, found)


def test_every_published_label_and_help_has_english():
    found: list[tuple[str, str]] = []
    _labels(catalog_payload(), found)
    _labels(nodes_payload(), found)
    missing = sorted({text for _key, text in found if not _covered(text)})
    assert missing == []


def test_each_http_error_code_has_an_english_wording():
    """Fixed sentences translate. An unknown sentence keeps its reason."""

    assert localize_detail("PIN falsch", "en", "pin_invalid") == "Wrong PIN"
    specific = "ma2.port: muss zwischen 1 und 65535 liegen"
    assert localize_detail(specific, "en", "validation_error") == specific
    german = "Interner Hinweis, der nicht übersetzt ist."
    for code, english in ERROR_CODE_EN.items():
        assert english
        assert english != german
        assert localize_detail(german, "de", code) == german
        assert localize_detail(german, "en", code) == german


async def _client(config) -> TestClient:
    client = TestClient(TestServer(create_app(config, dist_dir=Path("/nonexistent"))))
    await client.start_server()
    return client


def _field(body: dict, path: str) -> dict:
    return next(field for field in body["fields"] if field["path"] == path)


def _port(body: dict, type_id: str, name: str) -> dict:
    node = next(item for item in body["types"] if item["id"] == type_id)
    return next(port for port in node["ports"] if port["name"] == name)


def _assert_ports(body: dict) -> None:
    for node in body["types"]:
        for port in node["ports"]:
            assert port["label"], node["id"]
            assert port["label"] != port["name"], f"{node['id']}.{port['name']}"
            assert "{" not in port["label"], f"{node['id']}.{port['name']} {port['label']}"


async def test_schema_and_nodes_follow_accept_language(config):
    client = await _client(config)
    try:
        german = await (await client.get("/api/config/schema")).json()
        led = _field(german, "led.enabled")
        assert led["label"] == "LEDs am ASL schalten"
        german_help = led["help"]

        english = await (
            await client.get("/api/config/schema", headers={"Accept-Language": "en"})
        ).json()
        led_en = _field(english, "led.enabled")
        assert led_en["label"] == "Enable the ASL LEDs"
        assert led_en["help"] != german_help
        assert "LEDs am ASL" not in led_en["help"]

        nodes = await (await client.get("/api/graph/nodes")).json()
        assert _port(nodes, "ma.command", "in")["label"] == "Bank wählen"
        _assert_ports(nodes)
        nodes_en = await (
            await client.get("/api/graph/nodes", headers={"Accept-Language": "en-GB"})
        ).json()
        assert _port(nodes_en, "ma.command", "in")["label"] == "Select bank"
        _assert_ports(nodes_en)
    finally:
        await client.close()
