"""MCP wiring tools that check or change graphs: validate, save, activate, delete."""

from __future__ import annotations

import copy
import logging

import pytest

from ma2pi.graph.arrange import arrange
from ma2pi.mcp.protocol import ToolError
from ma2pi.mcp.tools.wiring_write import wiring_validate_tools, wiring_write_tools
from ma2pi.web.keys import BUS_KEY, PRESENCE_KEY
from ma2pi.web.presence import TTL, WiringPresence
from ma2pi.web.serialize import redacted_config

from .mcp_helpers import context, make_store, rpc, start_client

HOLD = {
    "title": "Halten",
    "nodes": {
        "key": {"type": "input.control", "control": "v1", "consume": True, "x": 10, "y": 20},
        "go": {"type": "ma.hardkey", "hardkey": "GO_PLUS", "x": 300, "y": 20},
    },
    "wires": {"go.in": "key.held"},
}
COMMAND = {
    "title": "Befehl",
    "nodes": {
        "key": {"type": "input.control", "control": "v2"},
        "cmd": {"type": "ma.command", "text": "Go Exec 1.1"},
    },
    "wires": {"cmd.in": "key.pressed"},
}


@pytest.fixture
async def setup(tmp_path):
    store = make_store(tmp_path)
    client = await start_client(store)
    ctx = context(client)
    tools = {tool.name: tool for tool in (*wiring_validate_tools(ctx), *wiring_write_tools(ctx))}
    yield client, store, tools
    await client.close()


async def _enable(store, **mcp):
    await store.apply({"mcp": {"write": True, **mcp}})


async def _raises(tool, arguments, *needles):
    with pytest.raises(ToolError) as raised:
        await tool.handler(arguments)
    for needle in needles:
        assert needle in str(raised.value)


def _save(store, draft, graph="hold", **extra):
    return {"graph": graph, "draft": draft, "expected_generation": store.generation, **extra}


def _outside_graphs(store):
    data = redacted_config(store.config)
    data.pop("graphs", None)
    data.pop("graph", None)
    return data


def test_tools_in_fixed_order_with_read_only_flags(setup):
    _, _, tools = setup
    assert list(tools) == ["wiring_validate", "wiring_save_graph", "wiring_activate", "wiring_delete_graph"]
    assert [tool.read_only for tool in tools.values()] == [True, False, False, False]


# ---------------------------------------------------------------------------
# wiring_validate


async def test_validate_a_new_graph_writes_nothing(setup):
    _, store, tools = setup
    generation = store.generation
    result = await tools["wiring_validate"].handler({"graph": "hold", "draft": HOLD})
    assert result["valid"] is True and result["is_new"] is True and result["changed"] is True
    assert sorted(result["summary"]["nodes_added"]) == ["go", "key"]
    assert result["summary"]["wires_set"] == ["go.in"]
    assert any("wiring_activate" in note for note in result["notes"])
    assert "enabled" not in result["patch"]["graphs"]["hold"]
    assert "hold" not in store.config.graphs
    assert store.generation == generation


async def test_validate_names_the_path_of_a_wrong_wire(setup):
    _, _, tools = setup
    bad = copy.deepcopy(HOLD)
    bad["wires"] = {"go.in": "key.pressed"}  # pulse into a bool input
    await _raises(tools["wiring_validate"], {"graph": "hold", "draft": bad}, "graphs.hold")


async def test_validate_rejects_standard_and_bad_arguments(setup):
    _, _, tools = setup
    validate = tools["wiring_validate"]
    await _raises(validate, {"graph": "standard", "draft": HOLD}, "standard")
    await _raises(validate, {"graph": "", "draft": HOLD}, "graph")
    await _raises(validate, {"graph": "hold", "draft": "x"}, "draft")
    await _raises(validate, {"graph": "hold", "draft": {"nodes": []}}, "draft.nodes")


async def test_validate_reports_an_unchanged_graph(setup):
    _, store, tools = setup
    arranged = copy.deepcopy(HOLD)
    for node_id, (x, y) in arrange(HOLD["nodes"], HOLD["wires"]).items():
        arranged["nodes"][node_id]["x"] = x
        arranged["nodes"][node_id]["y"] = y
    await store.apply({"graphs": {"hold": arranged}})
    result = await tools["wiring_validate"].handler({"graph": "hold", "draft": HOLD})
    assert result["changed"] is False and result["is_new"] is False and "patch" not in result


async def test_validate_reports_a_command_and_the_switch_it_needs(setup):
    _, _, tools = setup
    result = await tools["wiring_validate"].handler({"graph": "cmd", "draft": COMMAND})
    assert result["valid"] is True
    assert any("mcp.allow_commands" in note and "graphs.cmd.nodes.cmd" in note for note in result["notes"])


# ---------------------------------------------------------------------------
# wiring_save_graph


async def test_save_is_refused_while_write_is_off_and_when_stale(setup):
    _, store, tools = setup
    await _raises(tools["wiring_save_graph"], _save(store, HOLD), "mcp.write")
    await _enable(store)
    await _raises(tools["wiring_save_graph"], {**_save(store, HOLD), "expected_generation": 0}, "Veraltet")
    await _raises(tools["wiring_save_graph"], {"graph": "hold", "draft": HOLD}, "expected_generation")
    assert "hold" not in store.config.graphs


async def test_save_creates_a_graph_switched_off_with_a_backup_and_an_event(setup):
    client, store, tools = setup
    await _enable(store)
    before_backups = len(store.backups())
    events = client.app[BUS_KEY].subscribe()
    result = await tools["wiring_save_graph"].handler(_save(store, HOLD))
    assert result["saved"] is True and result["created"] is True and result["active"] is False
    assert "wiring_activate" in result["next_step"]
    graph = store.config.graphs["hold"]
    assert store.config.graph.active != "hold"
    expected = arrange(HOLD["nodes"], HOLD["wires"])
    assert (graph.nodes["key"].x, graph.nodes["key"].y) == expected["key"]
    assert len(store.backups()) == before_backups + 1
    assert events.get_nowait() == {"type": "config", "data": {"generation": store.generation}}


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


async def test_save_announces_mcp_and_the_session_expires(setup):
    client, store, tools = setup
    await _enable(store)
    clock = _Clock()
    client.app[PRESENCE_KEY] = WiringPresence(clock=clock)
    events = client.app[BUS_KEY].subscribe()
    await tools["wiring_save_graph"].handler(_save(store, HOLD))
    assert events.get_nowait()["type"] == "config"
    event = events.get_nowait()
    session = event["data"]["sessions"][0]
    assert event["type"] == "presence"
    assert session["name"] == "MCP · wiring_save_graph"
    assert session["graph"] == "hold"
    assert session["touch"] == {"kind": "node", "id": "go"}
    assert session["written"] == [
        {"kind": "node", "id": "key"},
        {"kind": "node", "id": "go"},
        {"kind": "wire", "id": "go.in"},
    ]
    assert set(session) == {"id", "name", "color", "graph", "touch", "written"}
    clock.now = TTL
    assert client.app[PRESENCE_KEY].publish(client.app[BUS_KEY]) is True
    assert events.get_nowait()["data"]["sessions"] == []


async def test_activate_and_delete_announce_their_tool_name(setup):
    client, store, tools = setup
    await _with_graph(store)
    await _enable(store)
    await tools["wiring_activate"].handler({"graph": "hold", "expected_generation": store.generation})
    assert client.app[PRESENCE_KEY].snapshot()[0]["name"] == "MCP · wiring_activate"
    await tools["wiring_activate"].handler(
        {"graph": "standard", "expected_generation": store.generation}
    )
    await tools["wiring_delete_graph"].handler(
        {"graph": "hold", "expected_generation": store.generation}
    )
    assert client.app[PRESENCE_KEY].snapshot()[0]["name"] == "MCP · wiring_delete_graph"


async def test_save_leaves_everything_outside_graphs_alone(setup):
    _, store, tools = setup
    await _enable(store)
    before = _outside_graphs(store)
    await tools["wiring_save_graph"].handler(_save(store, HOLD))
    assert _outside_graphs(store) == before


async def test_save_keeps_active_and_positions_of_an_existing_graph(setup):
    _, store, tools = setup
    await _enable(store)
    await tools["wiring_save_graph"].handler(_save(store, HOLD))
    await tools["wiring_activate"].handler(
        {"graph": "hold", "expected_generation": store.generation}
    )
    changed = copy.deepcopy(HOLD)
    changed["wires"] = {"go.in": "key.held"}
    changed["nodes"]["go"] = {"type": "ma.hardkey", "hardkey": "PAUSE"}  # no x/y in the draft
    changed["nodes"]["key"].pop("x"), changed["nodes"]["key"].pop("y")
    result = await tools["wiring_save_graph"].handler(_save(store, changed))
    graph = store.config.graphs["hold"]
    assert result["created"] is False and result["active"] is True and store.config.graph.active == "hold"
    assert graph.nodes["go"].params["hardkey"] == "PAUSE"
    expected = arrange(HOLD["nodes"], HOLD["wires"])
    assert (graph.nodes["go"].x, graph.nodes["go"].y) == expected["go"]
    assert (graph.nodes["key"].x, graph.nodes["key"].y) == expected["key"]
    assert result["summary"]["nodes_changed"] == ["go"]


async def test_save_removes_what_the_draft_leaves_out(setup):
    _, store, tools = setup
    await _enable(store)
    await tools["wiring_save_graph"].handler(_save(store, HOLD))
    smaller = {"title": "Halten", "nodes": {"key": HOLD["nodes"]["key"]}, "wires": {}}
    result = await tools["wiring_save_graph"].handler(_save(store, smaller))
    assert list(store.config.graphs["hold"].nodes) == ["key"]
    assert result["summary"]["nodes_removed"] == ["go"]
    assert result["summary"]["wires_removed"] == ["go.in"]


async def test_save_without_a_change_writes_nothing(setup):
    _, store, tools = setup
    await _enable(store)
    await tools["wiring_save_graph"].handler(_save(store, HOLD))
    generation = store.generation
    result = await tools["wiring_save_graph"].handler(_save(store, HOLD))
    assert result["saved"] is False and store.generation == generation


async def test_save_refuses_standard_and_an_invalid_graph(setup):
    _, store, tools = setup
    await _enable(store)
    await _raises(tools["wiring_save_graph"], _save(store, HOLD, graph="standard"), "standard")
    bad = copy.deepcopy(HOLD)
    bad["wires"] = {"go.in": "key.pressed"}
    generation = store.generation
    await _raises(tools["wiring_save_graph"], _save(store, bad), "graphs.hold")
    assert "hold" not in store.config.graphs and store.generation == generation


async def test_a_new_command_node_needs_allow_commands(setup):
    _, store, tools = setup
    await _enable(store)
    await _raises(tools["wiring_save_graph"], _save(store, COMMAND, graph="cmd"), "mcp.allow_commands", "graphs.cmd.nodes.cmd")
    assert "cmd" not in store.config.graphs
    await store.apply({"mcp": {"allow_commands": True}})
    await tools["wiring_save_graph"].handler(_save(store, COMMAND, graph="cmd"))
    assert store.config.graphs["cmd"].nodes["cmd"].params["text"] == "Go Exec 1.1"


async def test_a_changed_command_needs_the_switch_but_an_unchanged_one_does_not(setup):
    _, store, tools = setup
    await store.apply({"graphs": {"cmd": COMMAND}})
    await _enable(store)
    renamed = copy.deepcopy(COMMAND)
    renamed["title"] = "Anderer Titel"
    await tools["wiring_save_graph"].handler(_save(store, renamed, graph="cmd"))  # command unchanged
    assert store.config.graphs["cmd"].title == "Anderer Titel"
    other = copy.deepcopy(renamed)
    other["nodes"]["cmd"]["text"] = "Go Exec 2.1"
    await _raises(tools["wiring_save_graph"], _save(store, other, graph="cmd"), "mcp.allow_commands")
    assert store.config.graphs["cmd"].nodes["cmd"].params["text"] == "Go Exec 1.1"


async def test_save_writes_a_journal_line_with_the_graph(setup, caplog):
    _, store, tools = setup
    await _enable(store, allow_commands=True)
    with caplog.at_level(logging.INFO, logger="ma2pi.mcp"):
        await tools["wiring_save_graph"].handler(_save(store, COMMAND, graph="cmd"))
    [line] = [record.getMessage() for record in caplog.records if record.name == "ma2pi.mcp"]
    assert "wiring_save_graph" in line and "graphs.cmd" in line and "Go Exec 1.1" in line


# ---------------------------------------------------------------------------
# wiring_activate and wiring_delete_graph


async def _with_graph(store):
    await store.apply({"graphs": {"hold": HOLD}})


async def test_activate_is_refused_while_write_is_off_and_when_stale(setup):
    _, store, tools = setup
    await _with_graph(store)
    arguments = {"graph": "hold", "expected_generation": store.generation}
    await _raises(tools["wiring_activate"], arguments, "mcp.write")
    await _enable(store)
    await _raises(tools["wiring_activate"], {**arguments, "expected_generation": 0}, "Veraltet")
    assert store.config.graph.active != "hold"


async def test_activate_switches_only_the_graph_and_announces_it(setup):
    client, store, tools = setup
    await _with_graph(store)
    await _enable(store)
    before = _outside_graphs(store)
    events = client.app[BUS_KEY].subscribe()
    result = await tools["wiring_activate"].handler(
        {"graph": "hold", "expected_generation": store.generation}
    )
    assert result["saved"] is True and store.config.graph.active == "hold"
    assert _outside_graphs(store) == before
    assert events.get_nowait() == {"type": "config", "data": {"generation": store.generation}}
    again = await tools["wiring_activate"].handler(
        {"graph": "hold", "expected_generation": store.generation}
    )
    assert again["saved"] is False
    await tools["wiring_activate"].handler(
        {"graph": "standard", "expected_generation": store.generation}
    )
    assert store.config.graph.active == "standard"


async def test_activate_rejects_unknown_and_empty(setup):
    _, store, tools = setup
    await _enable(store)
    base = {"expected_generation": store.generation}
    await _raises(tools["wiring_activate"], {**base, "graph": "nope"}, "nope")
    await _raises(tools["wiring_activate"], {**base, "graph": ""}, "graph")


async def test_activate_writes_a_journal_line_with_the_graph(setup, caplog):
    _, store, tools = setup
    await _with_graph(store)
    await _enable(store)
    with caplog.at_level(logging.INFO, logger="ma2pi.mcp"):
        await tools["wiring_activate"].handler(
            {"graph": "hold", "expected_generation": store.generation}
        )
    [line] = [record.getMessage() for record in caplog.records if record.name == "ma2pi.mcp"]
    assert "wiring_activate" in line and "hold" in line


async def test_delete_is_refused_while_write_is_off_and_when_stale(setup):
    _, store, tools = setup
    await _with_graph(store)
    arguments = {"graph": "hold", "expected_generation": store.generation}
    await _raises(tools["wiring_delete_graph"], arguments, "mcp.write")
    await _enable(store)
    await _raises(tools["wiring_delete_graph"], {**arguments, "expected_generation": 0}, "Veraltet")
    assert "hold" in store.config.graphs


async def test_delete_removes_only_the_graph(setup):
    client, store, tools = setup
    await _with_graph(store)
    await _enable(store)
    before = _outside_graphs(store)
    events = client.app[BUS_KEY].subscribe()
    result = await tools["wiring_delete_graph"].handler(
        {"graph": "hold", "expected_generation": store.generation}
    )
    assert result["deleted"] is True and "hold" not in store.config.graphs
    assert _outside_graphs(store) == before
    assert events.get_nowait() == {"type": "config", "data": {"generation": store.generation}}


async def test_delete_rejects_standard_unknown_and_the_active_graph(setup):
    _, store, tools = setup
    await _enable(store)
    base = {"expected_generation": store.generation}
    await _raises(tools["wiring_delete_graph"], {**base, "graph": "standard"}, "standard")
    await _raises(tools["wiring_delete_graph"], {**base, "graph": "nope"}, "nope")
    await _with_graph(store)
    await tools["wiring_activate"].handler({**base, "graph": "hold", "expected_generation": store.generation})
    await _raises(
        tools["wiring_delete_graph"],
        {"graph": "hold", "expected_generation": store.generation},
        "aktive Graph",
        "wiring_activate",
    )
    assert "hold" in store.config.graphs


async def test_save_and_activate_over_http_end_to_end(setup, monkeypatch):
    from ma2pi.mcp import registry

    client, store, _ = setup
    monkeypatch.setattr(registry, "FACTORIES", (wiring_validate_tools, wiring_write_tools))
    await _enable(store)
    headers = {"Content-Type": "application/json", "MCP-Protocol-Version": "2025-06-18"}

    async def call(name, arguments, ident):
        body = rpc("tools/call", {"name": name, "arguments": arguments}, ident=ident)
        return (await (await client.post("/mcp", data=body, headers=headers)).json())["result"]

    saved = await call("wiring_save_graph", _save(store, HOLD), 1)
    assert saved["isError"] is False and saved["structuredContent"]["created"] is True
    activated = await call(
        "wiring_activate", {"graph": "hold", "expected_generation": store.generation}, 2
    )
    assert activated["isError"] is False and store.config.graph.active == "hold"
    refused = await call("wiring_save_graph", {**_save(store, HOLD), "expected_generation": 0}, 3)
    assert refused["isError"] is True and "Veraltet" in refused["content"][0]["text"]
