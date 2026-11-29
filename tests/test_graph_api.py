"""``/api/graph/*`` and the live watch."""

from __future__ import annotations

import json
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from ma2pi.graph.nodes import NODE_TYPES
from ma2pi.graph.runtime import GraphRuntime
from ma2pi.graph.validate import validate_config
from ma2pi.graph.watch import LEASE_SECONDS, GraphWatch
from ma2pi.web import create_app

from .graph_helpers import RecordingSinks, graph_config, key, make_graph
from .test_graph_nodes import ctrl

HEADERS = {"X-Ma2pi-Request": "1"}


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def _runtime(config):
    runtime = GraphRuntime(RecordingSinks(), clock=lambda: 0.0)
    runtime.load(config, validate_config(config), 0.0)
    return runtime


def _config(make_config, **extra):
    nodes = {"k": ctrl(), "t": {"type": "state.toggle"}, "s": {"type": "status.signal", "name": "lit"}}
    return graph_config(
        make_config,
        {"g": make_graph(nodes, {"t.toggle": "k.pressed", "s.in": "t.out"})},
        **extra,
    )


async def _client(config, **kwargs) -> TestClient:
    client = TestClient(TestServer(create_app(config, dist_dir=Path("/nonexistent"), **kwargs)))
    await client.start_server()
    return client


async def test_node_catalog_is_the_registry(make_config):
    client = await _client(_config(make_config))
    try:
        body = await (await client.get("/api/graph/nodes")).json()
        assert [t["id"] for t in body["types"]] == list(NODE_TYPES)
        assert body["signals"] == ["bool", "pulse", "delta", "number"]
        toggle = next(t for t in body["types"] if t["id"] == "state.toggle")
        assert toggle["kind"] == "state" and {p["name"] for p in toggle["ports"]} == {"toggle", "set", "reset", "out"}
        assert "secret" not in json.dumps(body).lower()
    finally:
        await client.close()


async def test_standard_graph_endpoint(make_config):
    client = await _client(_config(make_config, standard="on"))
    try:
        body = await (await client.get("/api/graph/standard")).json()
        assert body["active"] is True
        assert {"nodes", "wires", "title"} <= set(body["graph"])
        assert body["notes"] == []
        assert "status_screen_encoder_active" in body["graph"]["nodes"]
        # settings only lists nodes that exist in the compiled graph
        assert set(body["settings"]) <= set(body["graph"]["nodes"])
    finally:
        await client.close()


async def test_standard_settings_name_led_catalog_paths(make_config):
    """With LED output on, each LED node lists its catalog fields; toggles stay out."""

    from ma2pi.graph.standard import STANDARD_SETTINGS

    asl = "asl-mk2-e4b3"

    def with_led(data):
        data["led"].update(enabled=True, device=asl)
        data["mapping"]["keys"]["asl_bank"] = {"screen_mode": True}

    client = await _client(_config(make_config, standard="on", mutate=with_led))
    try:
        body = await (await client.get("/api/graph/standard")).json()
        assert body["settings"] == {nid: list(paths) for nid, paths in STANDARD_SETTINGS.items()}
        assert "toggle_key1" not in body["settings"]
        assert "modifier_key1" not in body["settings"]
        assert all(
            path not in {p for paths in body["settings"].values() for p in paths}
            for path in ("led.fine_control", "led.nipple_control", "led.enabled", "led.device")
        )
        assert "led_mode" in body["graph"]["nodes"]
    finally:
        await client.close()


async def test_standard_settings_absent_without_led_output(make_config):
    def no_led(data):
        data["led"]["enabled"] = False

    client = await _client(_config(make_config, standard="on", mutate=no_led))
    try:
        body = await (await client.get("/api/graph/standard")).json()
        assert body["settings"] == {}
        assert "led_mode" not in body["graph"]["nodes"]
    finally:
        await client.close()


async def test_watch_and_state_need_the_runtime(make_config):
    client = await _client(_config(make_config))
    try:
        assert (await client.get("/api/graph/state")).status == 503
        response = await client.post("/api/graph/watch", json={"graph": "g"}, headers=HEADERS)
        assert response.status == 503
    finally:
        await client.close()


async def test_state_shows_signals_and_node_outputs(make_config):
    config = _config(make_config)
    runtime = _runtime(config)
    runtime.on_event(key("fix", 1), 0.0)
    client = await _client(config, graph_watch=GraphWatch(runtime))
    try:
        body = await (await client.get("/api/graph/state")).json()
        assert body["signals"] == {"lit": True}
        assert body["graphs"]["g"]["active"] is True
        assert body["graphs"]["g"]["nodes"]["t"]["out"]["out"] is True
        one = await (await client.get("/api/graph/state?graph=g")).json()
        assert list(one["graphs"]) == ["g"]
        assert (await client.get("/api/graph/state?graph=nope")).status == 404
    finally:
        await client.close()


async def test_watch_needs_the_request_header_and_a_known_graph(make_config):
    config = _config(make_config)
    client = await _client(config, graph_watch=GraphWatch(_runtime(config)))
    try:
        assert (await client.post("/api/graph/watch", json={"graph": "g"})).status == 403
        assert (await client.post("/api/graph/watch", json={"graph": "x"}, headers=HEADERS)).status == 404
        assert (await client.post("/api/graph/watch", json={}, headers=HEADERS)).status == 422
        ok = await client.post("/api/graph/watch", json={"graph": "g"}, headers=HEADERS)
        assert await ok.json() == {"graph": "g", "expires_in": LEASE_SECONDS}
    finally:
        await client.close()


async def test_pin_protects_every_graph_route(make_config):
    config = _config(make_config, mutate=lambda d: d["web"].update(pin_enabled=True, pin="123456"))
    client = await _client(config, graph_watch=GraphWatch(_runtime(config)))
    try:
        for path in ("/api/graph/nodes", "/api/graph/standard", "/api/graph/state"):
            assert (await client.get(path)).status == 401, path
        assert (await client.post("/api/graph/watch", json={"graph": "g"}, headers=HEADERS)).status == 401
    finally:
        await client.close()


def test_watch_publishes_changes_only_and_only_while_leased(make_config):
    config = _config(make_config)
    runtime = _runtime(config)
    clock = Clock()
    messages: list[dict] = []
    watch = GraphWatch(runtime, messages.append, clock)
    assert watch.pump() == 0 and messages == []  # nobody watches
    watch.lease("g")
    assert watch.pump() == 1 and messages[0]["type"] == "graph_signals"
    assert set(messages[0]["data"]["nodes"]) == {"k", "t", "s"}  # the first message is complete
    assert watch.pump() == 0  # nothing changed
    runtime.on_event(key("fix", 1), 0.0)
    assert watch.pump() == 1
    assert messages[-1]["data"]["signals"] == {"lit": True}
    assert messages[-1]["data"]["nodes"]["t"]["out"] is True
    clock.now += LEASE_SECONDS + 1
    runtime.on_event(key("fix", 0), 0.0)
    assert watch.pump() == 0 and watch.watched() == []  # the lease ran out


def test_watch_adds_timestamped_changes_in_evaluation_order(make_config):
    """Extra fields: wall-clock ``ts`` and ``changes``; existing fields stay."""

    config = _config(make_config)
    runtime = _runtime(config)
    stamps = iter([1000.0 + i * 0.001 for i in range(20)])
    messages: list[dict] = []
    watch = GraphWatch(runtime, messages.append, Clock(), stamp=lambda: next(stamps))
    watch.lease("g")
    watch.pump()
    first = messages[0]["data"]
    assert first["graph"] == "g" and "nodes" in first and "signals" in first
    assert first["ts"] == 1000.0
    assert "changes" not in first  # the first picture is a snapshot, not a log
    messages.clear()
    runtime.on_event(key("fix", 1), 0.0)
    watch.pump()
    data = messages[-1]["data"]
    assert data["signals"] == {"lit": True}
    assert data["nodes"]["t"]["out"] is True
    assert data["events"]["k"]["pressed"] is True
    assert data["ts"] >= data["changes"][-1]["ts"]
    ports = [(item["node"], item["port"]) for item in data["changes"]]
    assert ("k", "pressed") in ports
    assert ("k", "held") in ports
    assert ("t", "out") in ports
    assert ports.index(("k", "pressed")) < ports.index(("t", "out"))
    assert all({"ts", "node", "port", "value"} <= set(item) for item in data["changes"])
    assert data["changes"][0]["ts"] <= data["changes"][-1]["ts"]


def test_watch_is_throttled_to_one_message_per_pump(make_config):
    config = _config(make_config)
    runtime = _runtime(config)
    messages: list[dict] = []
    watch = GraphWatch(runtime, messages.append, Clock())
    watch.lease("g")
    watch.pump()
    messages.clear()
    for index in range(100):  # 100 steps arrive between two pumps
        runtime.on_event(key("fix", index % 2), 0.0)
    watch.pump()
    assert len(messages) == 1


async def test_watch_messages_reach_the_event_stream(make_config):
    config = _config(make_config)
    runtime = _runtime(config)
    watch = GraphWatch(runtime)
    client = await _client(config, graph_watch=watch)
    try:
        ws = await client.ws_connect("/api/events")
        await ws.receive_json()  # the initial status
        await client.post("/api/graph/watch", json={"graph": "g"}, headers=HEADERS)
        watch.pump()
        message = await ws.receive_json(timeout=2)
        assert message["type"] == "graph_signals" and message["data"]["graph"] == "g"
        await ws.close()
    finally:
        await client.close()


async def test_taking_over_the_standard_graph_through_the_config_api(tmp_path):
    from .test_config_api import _app, _setup

    paths, store = _setup(tmp_path)
    runtime = GraphRuntime(RecordingSinks(), clock=lambda: 0.0)
    store.set_graph(runtime)
    client = await _app(store)
    try:
        standard = (await (await client.get("/api/graph/standard")).json())["graph"]
        before = paths.config.read_bytes()

        # Without switching the built-in off the copy collides with it: first by status signal.
        refused = await client.put("/api/config", json={"graphs": {"mein_standard": standard}}, headers=HEADERS)
        assert refused.status == 422
        detail = (await refused.json())["detail"]
        assert "graphs.mein_standard.nodes." in detail and "schon von graph.standard" in detail
        assert paths.config.read_bytes() == before

        # With the status signals renamed the LED notes collide as well.
        renamed = json.loads(json.dumps(standard))
        for nid, node in renamed["nodes"].items():
            if node["type"] == "status.signal":
                node["name"] = "kopie_" + node["name"]
        refused = await client.put("/api/config", json={"graphs": {"mein_standard": renamed}}, headers=HEADERS)
        assert refused.status == 422 and "Note" in (await refused.json())["detail"]

        # Switching the built-in off hands the scenarios to the copy.
        patch = {"graph": {"standard_scenarios": "off"}, "graphs": {"mein_standard": standard}}
        accepted = await client.put("/api/config", json=patch, headers=HEADERS)
        assert accepted.status == 200, await accepted.text()
        assert store.config.graph.standard_scenarios == "off"
        assert runtime.signals["screen_encoder_active"] is False
        runtime.on_event(key("ma", 1), 0.0)
        assert runtime.signals["screen_encoder_active"] is True
        runtime.on_event(key("ma", 0), 0.0)
        assert runtime.signals["screen_encoder_active"] is False
    finally:
        await client.close()


def test_the_documented_node_types_are_the_registry():
    """docs/api.md lists every node type once, and nothing else."""

    import re

    text = (Path(__file__).resolve().parent.parent / "docs" / "api.md").read_text(encoding="utf-8")
    section = text[text.index("### Knotentypen") : text.index("### `GET /api/graph/nodes`")]
    documented = re.findall(r"^\| `([a-z_]+\.[a-z_]+)` \|", section, re.M)
    assert documented == list(NODE_TYPES)


def test_the_readme_example_wires_what_it_says(make_config):
    """The example is valid and does what the text claims (see test_readme_examples)."""

    from .test_readme_examples import _examples

    body = next(body for kind, _, body in _examples() if kind == "graph")
    import tomllib

    graph = tomllib.loads(body)["graphs"]["layers"]
    config = graph_config(make_config, {"layers": {**graph}})
    runtime = _runtime(config)
    sinks = runtime.sinks
    runtime.on_event(key("asl_click_1", 1), 0.0)
    runtime.on_event(key("asl_click_2", 1), 0.0)  # layer changes while the key is held
    runtime.on_event(key("asl_click_1", 0), 0.0)
    runtime.on_event(key("asl_click_1", 1), 0.0)
    runtime.on_event(key("asl_click_1", 0), 0.0)
    assert [call[:3] for call in sinks.take()] == [
        ("key_press", "graph:layers.first", "FIX"),
        ("key_release", "graph:layers.first", "FIX"),
        ("key_press", "graph:layers.second", "SET"),
        ("key_release", "graph:layers.second", "SET"),
    ]


def test_watch_reports_pulses_and_steps_that_a_sample_would_miss(make_config):
    """A pulse is gone when the evaluation ends; the watcher gets it as an event."""

    config = _config(make_config)
    runtime = _runtime(config)
    messages: list[dict] = []
    watch = GraphWatch(runtime, messages.append, Clock())
    runtime.on_event(key("fix", 1), 0.0)  # nobody watches yet: nothing is collected
    watch.lease("g")
    watch.pump()
    messages.clear()
    runtime.on_event(key("fix", 0), 0.0)
    runtime.on_event(key("fix", 1), 0.0)
    watch.pump()
    data = messages[-1]["data"]
    assert data["events"]["k"] == {"pressed": True, "released": True}
    assert watch.pump() == 0  # collected once, then forgotten


def test_frontend_node_fixture_is_the_real_catalog():
    """The editor's tests draw the real node catalog; the fixture must not drift."""

    import os

    from ma2pi.web.routes.graph import nodes_payload

    path = Path(__file__).resolve().parents[1] / "web" / "src" / "lib" / "graph" / "nodes.fixture.json"
    expected = json.dumps(nodes_payload(), indent=2, ensure_ascii=False) + "\n"
    if os.environ.get("UPDATE_GOLDEN"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(expected, encoding="utf-8")
    assert path.read_text(encoding="utf-8") == expected, (
        "nodes.fixture.json veraltet: mit UPDATE_GOLDEN=1 pytest tests/test_graph_api.py neu erzeugen"
    )
