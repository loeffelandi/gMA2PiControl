"""HTTP ``/api/scenarios``: list, copy, title, delete, convert, restore."""

from __future__ import annotations

from aiohttp.test_utils import TestClient

from ma2pi.config import load_config
from ma2pi.config_store.scenarios import packaged_standard
from ma2pi.graph.runtime import GraphRuntime
from ma2pi.mapping import MappingEngine
from ma2pi.runtime import ConfigStore

from .conftest import NullSink
from .graph_helpers import RecordingSinks, key
from .test_config_api import _app, _setup
from .test_scenario_fileset import _fileset, _show_file, _texts, _validate
from .test_scenario_ops import _monolith

HEADERS = {"X-Ma2pi-Request": "1"}


async def _client(store: ConfigStore) -> TestClient:
    return await _app(store)


def _ids(body: dict) -> set[str]:
    return {item["id"] for item in body["scenarios"]}


async def test_get_scenarios_lists_managed_standard(tmp_path):
    _, store = _setup(tmp_path)
    client = await _client(store)
    try:
        response = await client.get("/api/scenarios")
        assert response.status == 200
        body = await response.json()
        assert body["managed"] is True
        assert body["active"] == "standard"
        assert body["generation"] == 0
        assert body["scenarios"] == [{"id": "standard", "title": "Standard"}]
        assert response.headers["ETag"] == '"0"'
    finally:
        await client.close()


async def test_copy_rename_delete_and_config_event(tmp_path):
    _, store = _setup(tmp_path)
    client = await _client(store)
    try:
        ws = await client.ws_connect("/api/events")
        await ws.receive_json()
        created = await client.post(
            "/api/scenarios",
            json={"id": "show", "title": "Show", "copy_from": "standard"},
            headers=HEADERS,
        )
        assert created.status == 201, await created.text()
        body = await created.json()
        assert body["managed"] is True
        assert body["active"] == "standard"
        assert body["generation"] == 1
        assert _ids(body) == {"standard", "show"}
        event = await ws.receive_json()
        assert event == {"type": "config", "data": {"generation": 1}}

        renamed = await client.patch(
            "/api/scenarios/show", json={"title": "Abend"}, headers=HEADERS
        )
        assert renamed.status == 200
        titles = {item["id"]: item["title"] for item in (await renamed.json())["scenarios"]}
        assert titles["show"] == "Abend"
        assert store.config.scenario.active == "standard"

        deleted = await client.delete("/api/scenarios/show", json={}, headers=HEADERS)
        assert deleted.status == 200
        assert _ids(await deleted.json()) == {"standard"}
        await ws.close()
    finally:
        await client.close()


async def test_copy_without_copy_from_uses_the_active_scenario(tmp_path):
    paths, store = _setup(tmp_path)
    client = await _client(store)
    try:
        created = await client.post(
            "/api/scenarios", json={"id": "copy", "title": "Kopie"}, headers=HEADERS
        )
        assert created.status == 201
        copy_path = paths.config.parent / "scenarios.d" / "copy.toml"
        assert copy_path.is_file()
        assert 'title = "Kopie"' in copy_path.read_text(encoding="utf-8")
        assert store.config.scenario.active == "standard"
    finally:
        await client.close()


async def test_duplicate_id_is_scenario_exists(tmp_path):
    _, store = _setup(tmp_path)
    client = await _client(store)
    try:
        response = await client.post(
            "/api/scenarios",
            json={"id": "standard", "title": "Nochmal"},
            headers=HEADERS,
        )
        assert response.status == 409
        assert await response.json() == {
            "error": "scenario_exists",
            "detail": "Ein Szenario mit dieser Kennung gibt es schon.",
        }
        assert store.generation == 0
    finally:
        await client.close()


async def test_invalid_id_is_a_field_error(tmp_path):
    _, store = _setup(tmp_path)
    client = await _client(store)
    try:
        response = await client.post(
            "/api/scenarios", json={"id": "Show", "title": "Show"}, headers=HEADERS
        )
        assert response.status == 422
        body = await response.json()
        assert body["error"] == "validation_error"
        assert body["field"] == "id"
    finally:
        await client.close()


async def test_delete_active_and_last_are_refused(tmp_path):
    _, store = _setup(tmp_path)
    client = await _client(store)
    try:
        only = await client.delete("/api/scenarios/standard", json={}, headers=HEADERS)
        assert only.status == 409
        assert (await only.json())["error"] == "scenario_last"
        assert store.generation == 0

        await client.post(
            "/api/scenarios", json={"id": "show", "title": "Show"}, headers=HEADERS
        )
        active = await client.delete("/api/scenarios/standard", json={}, headers=HEADERS)
        assert active.status == 409
        assert (await active.json())["error"] == "scenario_active"

        gone = await client.delete("/api/scenarios/show", json={}, headers=HEADERS)
        assert gone.status == 200
        last = await client.delete("/api/scenarios/standard", json={}, headers=HEADERS)
        assert last.status == 409
        assert (await last.json())["error"] == "scenario_last"
    finally:
        await client.close()


async def test_put_config_switches_active_and_unknown_is_a_field_error(tmp_path):
    _, store = _setup(tmp_path)
    client = await _client(store)
    try:
        await client.post(
            "/api/scenarios", json={"id": "show", "title": "Show"}, headers=HEADERS
        )
        switched = await client.put(
            "/api/config", json={"scenario": {"active": "show"}}, headers=HEADERS
        )
        assert switched.status == 200
        body = await switched.json()
        assert body["config"]["scenario"]["active"] == "show"
        assert store.generation == 2

        missing = await client.put(
            "/api/config", json={"scenario": {"active": "gibtsnicht"}}, headers=HEADERS
        )
        assert missing.status == 422
        error = await missing.json()
        assert error["error"] == "validation_error"
        assert error["field"] == "scenario.active"
        assert store.config.scenario.active == "show"
    finally:
        await client.close()


async def test_stale_generation_rejects_a_scenario_switch(tmp_path):
    _, store = _setup(tmp_path)
    client = await _client(store)
    try:
        await client.post(
            "/api/scenarios", json={"id": "show", "title": "Show"}, headers=HEADERS
        )
        stale = await client.put(
            "/api/config",
            json={"scenario": {"active": "show"}},
            headers={**HEADERS, "If-Match": '"0"'},
        )
        assert stale.status == 412
        assert (await stale.json())["error"] == "stale_config"
        assert store.config.scenario.active == "standard"
        assert store.generation == 1
    finally:
        await client.close()


async def test_convert_unmanaged_and_second_call_is_scenarios_managed(tmp_path, raw_config):
    paths = _monolith(tmp_path, raw_config)
    config = load_config(paths.config)
    store = ConfigStore(config, MappingEngine(config, NullSink()), paths, owner=None)
    client = await _client(store)
    try:
        listed = await (await client.get("/api/scenarios")).json()
        assert listed["managed"] is False
        assert listed["scenarios"] == [{"id": "standard", "title": "Standard"}]

        converted = await client.post("/api/scenarios/convert", json={}, headers=HEADERS)
        assert converted.status == 200, await converted.text()
        body = await converted.json()
        assert body["managed"] is True
        assert body["active"] == "standard"

        again = await client.post("/api/scenarios/convert", json={}, headers=HEADERS)
        assert again.status == 409
        assert (await again.json())["error"] == "scenarios_managed"
    finally:
        await client.close()


async def test_restore_standard_resets_only_standard_and_publishes(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config, {"show.toml": _show_file(raw_config)})
    from ma2pi.config_store import apply_patch

    apply_patch(
        paths,
        {"mapping": {"topology_interval_ms": 5000}},
        owner=None,
        validate=_validate(paths),
    )
    show_before = (paths.config.parent / "scenarios.d" / "show.toml").read_text(
        encoding="utf-8"
    )
    config = load_config(paths.config)
    store = ConfigStore(config, MappingEngine(config, NullSink()), paths, owner=None)
    client = await _client(store)
    try:
        ws = await client.ws_connect("/api/events")
        await ws.receive_json()
        restored = await client.post(
            "/api/scenarios/standard/restore", json={}, headers=HEADERS
        )
        assert restored.status == 200, await restored.text()
        assert store.config.mapping.topology_interval_ms != 5000
        assert (paths.config.parent / "scenarios.d" / "standard.toml").read_text(
            encoding="utf-8"
        ) == packaged_standard()
        assert (paths.config.parent / "scenarios.d" / "show.toml").read_text(
            encoding="utf-8"
        ) == show_before
        event = await ws.receive_json()
        assert event["type"] == "config"
        assert store.backups()
        await ws.close()
    finally:
        await client.close()


async def test_restore_standard_rejects_unknown_controls_without_writing(
    tmp_path, raw_config, monkeypatch
):
    paths = _fileset(tmp_path, raw_config)
    before = _texts(paths)
    config = load_config(paths.config)
    store = ConfigStore(config, MappingEngine(config, NullSink()), paths, owner=None)
    bad = (
        '[scenario]\ntitle = "Standard"\n\n'
        '[mapping.keys.gibt_es_nicht]\nhardkey = "Fix"\n'
    )
    monkeypatch.setattr(
        "ma2pi.config_store.scenarios.packaged_standard", lambda: bad
    )
    client = await _client(store)
    try:
        response = await client.post(
            "/api/scenarios/standard/restore", json={}, headers=HEADERS
        )
        assert response.status == 422
        body = await response.json()
        assert body["error"] == "validation_error"
        assert body["field"] == "mapping.keys.gibt_es_nicht"
        assert _texts(paths) == before
        assert store.generation == 0
    finally:
        await client.close()


async def test_takeover_stores_the_graph_only_in_the_active_scenario(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config, {"show.toml": _show_file(raw_config)})
    config = load_config(paths.config)
    store = ConfigStore(config, MappingEngine(config, NullSink()), paths, owner=None)
    runtime = GraphRuntime(RecordingSinks(), clock=lambda: 0.0)
    store.set_graph(runtime)
    client = await _client(store)
    try:
        standard = (await (await client.get("/api/graph/standard")).json())["graph"]
        show_before = (paths.config.parent / "scenarios.d" / "show.toml").read_text(
            encoding="utf-8"
        )
        accepted = await client.put(
            "/api/config",
            json={
                "graph": {"standard_scenarios": "off"},
                "graphs": {"mein_standard": standard},
            },
            headers=HEADERS,
        )
        assert accepted.status == 200, await accepted.text()
        main = paths.config.read_text(encoding="utf-8")
        active = (paths.config.parent / "scenarios.d" / "standard.toml").read_text(
            encoding="utf-8"
        )
        assert "mein_standard" in active
        assert "off" in active
        assert "mein_standard" not in main
        assert (paths.config.parent / "scenarios.d" / "show.toml").read_text(
            encoding="utf-8"
        ) == show_before
        assert store.config.graph.standard_scenarios == "off"
        assert "mein_standard" in store.config.graphs
        assert runtime.signals["screen_encoder_active"] is False
        runtime.on_event(key("ma", 1), 0.0)
        assert runtime.signals["screen_encoder_active"] is True
    finally:
        await client.close()
