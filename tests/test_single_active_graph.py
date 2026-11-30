"""Single active graph: migration, runtime load, switch, reset, watch (tasks 2.2–3.4)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from ma2pi.banks import BankState
from ma2pi.config import ConfigError, load_config
from ma2pi.config.legacy import migrate_legacy_graph_file, needs_legacy_graph_migration
from ma2pi.config_store import ConfigPaths
from ma2pi.graph.runtime import GraphRuntime
from ma2pi.graph.standard import compile_standard
from ma2pi.graph.validate import validate_config_shadow
from ma2pi.graph.watch import GraphWatch
from ma2pi.mapping import MappingEngine
from ma2pi.runtime import ConfigStore, StaleConfig
from ma2pi.web import create_app
from ma2pi.web.serialize import serialize_graph

from .conftest import NullSink, copy_shipped_config
from .graph_helpers import RecordingSinks, graph_config, key, make_graph
from .test_graph_nodes import ctrl

HEADERS = {"X-Ma2pi-Request": "1"}
STAMP = datetime(2026, 11, 30, 12, 0, 0)


def _old_file(tmp_path: Path, extra: str = "") -> Path:
    copy_shipped_config(tmp_path / "config.toml")
    path = tmp_path / "config.toml"
    path.write_text(path.read_text(encoding="utf-8") + extra, encoding="utf-8")
    return path


def _graph_table(gid: str, *, enabled: bool | None = True) -> str:
    flag = "" if enabled is None else f"enabled = {'true' if enabled else 'false'}\n"
    return (
        f"\n[graphs.{gid}]\n"
        f"title = \"{gid}\"\n"
        f"{flag}"
        f"[graphs.{gid}.nodes.k]\n"
        f"type = \"input.control\"\n"
        f"control = \"fix\"\n"
        f"consume = true\n"
        f"[graphs.{gid}.nodes.o]\n"
        f"type = \"ma.hardkey\"\n"
        f"hardkey = \"FIX\"\n"
        f"[graphs.{gid}.wires]\n"
        f"\"o.in\" = \"k.held\"\n"
    )


def test_legacy_form_is_detected_only_from_old_keys():
    assert needs_legacy_graph_migration({"graph": {"standard_scenarios": "on"}})
    assert needs_legacy_graph_migration({"graphs": {"g": {"enabled": True}}})
    assert not needs_legacy_graph_migration({"graph": {"active": "standard"}})
    assert not needs_legacy_graph_migration({"graph": {"active": "g"}, "graphs": {"g": {"enabled": False}}})
    assert not needs_legacy_graph_migration({"ma2": {}})


def test_migration_standard_on_without_graphs(tmp_path, caplog):
    path = _old_file(tmp_path, '\n[graph]\nstandard_scenarios = "on"\n')
    before = path.read_text(encoding="utf-8")
    assert migrate_legacy_graph_file(path, now=STAMP) is True
    config = load_config(path)
    assert config.graph.active == "standard" and config.graphs == {}
    assert config.schema_version == 2
    assert list((tmp_path / "backups").glob("config-20261130-120000.toml"))
    assert "standard_scenarios" not in path.read_text(encoding="utf-8")
    assert migrate_legacy_graph_file(path, now=STAMP) is False
    assert path.read_text(encoding="utf-8") != before


def test_migration_on_with_enabled_user_graphs_logs(tmp_path, caplog):
    path = _old_file(
        tmp_path,
        '\n[graph]\nstandard_scenarios = "on"\n' + _graph_table("alpha") + _graph_table("beta"),
    )
    with caplog.at_level("WARNING", logger="ma2pi.config"):
        assert migrate_legacy_graph_file(path, now=STAMP) is True
    config = load_config(path)
    assert config.graph.active == "standard"
    assert set(config.graphs) == {"alpha", "beta"}
    assert "wirken aber nicht" in caplog.text and "alpha" in caplog.text


def test_migration_off_one_enabled_graph(tmp_path):
    path = _old_file(
        tmp_path,
        '\n[graph]\nstandard_scenarios = "off"\n' + _graph_table("mine"),
    )
    migrate_legacy_graph_file(path, now=STAMP)
    config = load_config(path)
    assert config.graph.active == "mine" and "mine" in config.graphs


def test_migration_off_several_enabled_logs_first(tmp_path, caplog):
    path = _old_file(
        tmp_path,
        '\n[graph]\nstandard_scenarios = "off"\n' + _graph_table("first") + _graph_table("second"),
    )
    with caplog.at_level("WARNING", logger="ma2pi.config"):
        migrate_legacy_graph_file(path, now=STAMP)
    config = load_config(path)
    assert config.graph.active == "first"
    assert set(config.graphs) == {"first", "second"}
    assert "first" in caplog.text and "second" in caplog.text


def test_migration_off_none_enabled_logs(tmp_path, caplog):
    path = _old_file(
        tmp_path,
        '\n[graph]\nstandard_scenarios = "off"\n' + _graph_table("quiet", enabled=False),
    )
    with caplog.at_level("WARNING", logger="ma2pi.config"):
        migrate_legacy_graph_file(path, now=STAMP)
    config = load_config(path)
    assert config.graph.active == "standard" and "quiet" in config.graphs
    assert "kein Graph war eingeschaltet" in caplog.text


def test_new_form_is_not_rewritten(tmp_path):
    path = _old_file(tmp_path, '\n[graph]\nactive = "standard"\n')
    before = path.read_text(encoding="utf-8")
    assert migrate_legacy_graph_file(path, now=STAMP) is False
    assert path.read_text(encoding="utf-8") == before
    assert not (tmp_path / "backups").exists()
    assert load_config(path).graph.active == "standard"


def test_load_config_migrates_then_parses(tmp_path):
    path = _old_file(tmp_path, '\n[graph]\nstandard_scenarios = "on"\n')
    config = load_config(path)
    assert config.graph.active == "standard" and config.schema_version == 2


def test_builtin_standard_loads_as_shadow(make_config):
    config = make_config(lambda data: data.__setitem__("graph", {"active": "standard"}))
    executed, shadow = validate_config_shadow(config)
    assert set(shadow) == {"standard"}
    assert "standard" not in executed
    runtime = GraphRuntime(RecordingSinks(), clock=lambda: 0.0)
    runtime.load_config(config, 0.0)
    assert runtime.graphs["standard"].shadow
    assert runtime.on_event(key("fix", 1), 0.0) is False


def test_stored_standard_replaces_builtin(make_config):
    graph = serialize_graph(compile_standard(make_config()))
    config = graph_config(make_config, {"standard": graph}, standard="on")
    executed, shadow = validate_config_shadow(config)
    assert set(executed) == {"standard"} and shadow == {}
    runtime = GraphRuntime(RecordingSinks(), clock=lambda: 0.0)
    runtime.load_config(config, 0.0)
    assert not runtime.graphs["standard"].shadow
    assert "standard_banks" not in runtime.graphs


def test_other_graph_is_the_only_one_loaded(make_config):
    nodes = {"k": ctrl(consume=True), "o": {"type": "ma.hardkey", "hardkey": "FIX"}}
    other = {"k": ctrl(consume=True), "o": {"type": "ma.hardkey", "hardkey": "SET"}}
    config = graph_config(
        make_config,
        {"mine": make_graph(nodes, {"o.in": "k.held"}), "other": make_graph(other, {"o.in": "k.held"})},
    )
    assert config.graph.active == "mine"
    runtime, sinks = _runtime(config)
    assert set(runtime.graphs) == {"mine"}
    assert runtime.on_event(key("fix", 1), 0.0) is True
    assert sinks.take()[0][0] == "key_press"


def test_switch_does_not_replay_a_held_key(make_config):
    hold = make_graph(
        {"k": ctrl(consume=True), "o": {"type": "ma.hardkey", "hardkey": "FIX"}},
        {"o.in": "k.held"},
    )
    idle = make_graph(
        {"k": ctrl("ma"), "o": {"type": "ma.hardkey", "hardkey": "SET"}},
        {"o.in": "k.held"},
    )
    first = graph_config(make_config, {"hold": hold, "idle": idle}, mutate=lambda d: d.__setitem__("graph", {"active": "hold"}))
    second = graph_config(make_config, {"hold": hold, "idle": idle}, mutate=lambda d: d.__setitem__("graph", {"active": "idle"}))
    runtime, sinks = _runtime(first)
    runtime.on_event(key("fix", 1), 0.0)
    sinks.take()
    runtime.load_config(second, 1.0)
    assert runtime.register == {}
    assert "idle" in runtime.graphs and "hold" not in runtime.graphs
    calls = sinks.take()
    assert any(c[0] == "release_owners" for c in calls)
    assert not any(c[0] == "key_press" for c in calls)


def _runtime(config):
    sinks = RecordingSinks()
    runtime = GraphRuntime(sinks, clock=lambda: 0.0)
    runtime.load_config(config, 0.0)
    return runtime, sinks


async def _ok(candidate, password=None):
    return None


def _hold_and_other():
    hold = make_graph(
        {
            "k": ctrl(),
            "b": {"type": "playback.button", "executor": 5, "button": 1, "transport": "web"},
            "t": {"type": "state.toggle", "initial": False},
            "s": {"type": "status.signal", "name": "one"},
        },
        {"b.in": "k.held", "t.toggle": "k.pressed", "s.in": "t.out"},
    )
    other = make_graph(
        {
            "k": ctrl("ma"),
            "t": {"type": "state.toggle", "initial": False},
            "s": {"type": "status.signal", "name": "two"},
        },
        {"t.toggle": "k.pressed", "s.in": "t.out"},
    )
    return hold, other


async def _store(tmp_path, *, graphs: dict, active: str):
    paths = ConfigPaths(state_dir=tmp_path / "state", etc_dir=tmp_path / "etc")
    paths.state_dir.mkdir(parents=True)
    copy_shipped_config(paths.config)
    config = load_config(paths.config)
    engine = MappingEngine(config, NullSink(), clock=lambda: 0.0)
    store = ConfigStore(config, engine, paths, tester=_ok)
    runtime = GraphRuntime(RecordingSinks(), clock=lambda: 0.0)
    runtime.load_config(config, 0.0)
    store.set_graph(runtime)
    banks = BankState(config)
    store.set_banks(banks)
    await store.apply({"graph": {"active": active}, "graphs": graphs})
    return store, runtime, banks


async def test_put_switch_releases_playback_and_resets_state(tmp_path):
    hold, other = _hold_and_other()
    store, runtime, _ = await _store(tmp_path, graphs={"hold": hold, "other": other}, active="hold")
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    assert runtime.graphs["hold"].by_id["t"].out["out"] is True
    sinks = runtime.sinks
    runtime.on_event(key("fix", 1), 0.0)
    sinks.take()
    await store.apply({"graph": {"active": "other"}})
    assert store.config.graph.active == "other"
    assert any(c[0] == "release_owners" for c in sinks.take())
    assert "hold" not in runtime.graphs
    await store.apply({"graph": {"active": "hold"}})
    assert runtime.graphs["hold"].by_id["t"].out["out"] is False


async def test_invalid_target_keeps_the_old_graph(tmp_path):
    hold, other = _hold_and_other()
    store, runtime, _ = await _store(tmp_path, graphs={"hold": hold, "other": other}, active="hold")
    with pytest.raises(ConfigError, match="graph.active"):
        await store.apply({"graph": {"active": "ghost"}})
    assert store.config.graph.active == "hold"
    assert "hold" in runtime.graphs


async def test_stale_generation_rejects_the_second_switch(tmp_path):
    hold, other = _hold_and_other()
    store, _, _ = await _store(tmp_path, graphs={"hold": hold, "other": other}, active="hold")
    generation = store.generation
    await store.apply({"graph": {"active": "other"}}, expected_generation=generation)
    with pytest.raises(StaleConfig):
        await store.apply({"graph": {"active": "hold"}}, expected_generation=generation)
    assert store.config.graph.active == "other"


async def test_banks_stay_across_a_switch(tmp_path):
    hold, other = _hold_and_other()
    store, _, banks = await _store(tmp_path, graphs={"hold": hold, "other": other}, active="hold")
    if "midicraft-enc" not in banks.snapshot():
        pytest.skip("keine Software-Bank im Testprofil")
    banks.set("midicraft-enc", 2)
    before = banks.active("midicraft-enc")
    await store.apply({"graph": {"active": "other"}})
    assert banks.active("midicraft-enc") == before


async def test_delete_active_graph_is_a_field_error(tmp_path):
    hold, other = _hold_and_other()
    store, _, _ = await _store(tmp_path, graphs={"hold": hold, "other": other}, active="hold")
    with pytest.raises(ConfigError, match="zuerst einen anderen Graphen aktivieren"):
        await store.apply({"graphs": {"hold": None}})
    assert "hold" in store.config.graphs


async def test_reset_stored_standard(tmp_path, make_config):
    graph = serialize_graph(compile_standard(make_config()))
    store, runtime, _ = await _store(
        tmp_path,
        graphs={"standard": graph, "other": make_graph({"k": ctrl()}, {})},
        active="standard",
    )
    client = TestClient(
        TestServer(
            create_app(
                store.config,
                dist_dir=Path("/nonexistent"),
                config_store=store,
                graph_watch=GraphWatch(runtime),
            )
        )
    )
    await client.start_server()
    try:
        response = await client.post("/api/graph/standard/reset", json={}, headers=HEADERS)
        body = await response.json()
        assert response.status == 200, body
        assert body["reset"] is True and "config" in body
        assert "standard" not in store.config.graphs
        assert store.config.graph.active == "standard"
        assert any(store._paths.backups.iterdir())
        again = await (await client.post("/api/graph/standard/reset", json={}, headers=HEADERS)).json()
        assert again["reset"] is False and "Vorgabe" in again["detail"]
        assert again["generation"] == store.generation
    finally:
        await client.close()


async def test_reset_leaves_another_graph_active(tmp_path, make_config):
    graph = serialize_graph(compile_standard(make_config()))
    store, _, _ = await _store(
        tmp_path,
        graphs={"standard": graph, "other": make_graph({"k": ctrl()}, {})},
        active="other",
    )
    client = TestClient(
        TestServer(create_app(store.config, dist_dir=Path("/nonexistent"), config_store=store))
    )
    await client.start_server()
    try:
        response = await client.post("/api/graph/standard/reset", json={}, headers=HEADERS)
        body = await response.json()
        assert response.status == 200, body
        assert body["reset"] is True
        assert store.config.graph.active == "other"
        assert "standard" not in store.config.graphs
    finally:
        await client.close()


async def test_watch_and_state_only_for_the_active_graph(make_config):
    hold = make_graph({"k": ctrl(), "t": {"type": "state.toggle"}}, {"t.toggle": "k.pressed"})
    other = make_graph({"k": ctrl("ma"), "t": {"type": "state.toggle"}}, {"t.toggle": "k.pressed"})

    def mutate(data):
        data["graph"] = {"active": "hold"}
        data["graphs"] = {"hold": hold, "other": other}

    config = make_config(mutate)
    runtime = GraphRuntime(RecordingSinks(), clock=lambda: 0.0)
    runtime.load_config(config, 0.0)
    client = TestClient(
        TestServer(create_app(config, dist_dir=Path("/nonexistent"), graph_watch=GraphWatch(runtime)))
    )
    await client.start_server()
    try:
        ok = await client.post("/api/graph/watch", json={"graph": "hold"}, headers=HEADERS)
        assert ok.status == 200
        inactive = await client.post("/api/graph/watch", json={"graph": "other"}, headers=HEADERS)
        assert inactive.status == 404
        body = await inactive.json()
        assert body["error"] == "unknown_graph" and "nicht aktiv" in body["detail"]
        unknown = await client.post("/api/graph/watch", json={"graph": "nope"}, headers=HEADERS)
        assert unknown.status == 404
        assert "unbekannt" in (await unknown.json())["detail"]
        inactive_state = await client.get("/api/graph/state?graph=other")
        assert inactive_state.status == 404
        assert "nicht aktiv" in (await inactive_state.json())["detail"]
        active = await (await client.get("/api/graph/state?graph=hold")).json()
        assert "hold" in active["graphs"]
    finally:
        await client.close()
