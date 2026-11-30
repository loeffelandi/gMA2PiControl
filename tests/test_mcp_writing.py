"""The shared MCP write path: switch, generation, boundary, free commands, journal."""

from __future__ import annotations

import json
import logging

import pytest

from ma2pi.mcp import registry
from ma2pi.mcp.boundary import commands_of, violations
from ma2pi.web.keys import BUS_KEY, CONFIG_STORE_KEY

from .mcp_helpers import JSON, call_probe, make_store, probe_tools, start_client

HEADERS = {**JSON, "MCP-Protocol-Version": "2025-06-18"}
HARDKEY = {"mapping": {"keys": {"v1": {"hardkey": "PAUSE", "command": None}}}}
COMMAND = {"mapping": {"keys": {"v1": {"command": "Go Exec 1.1", "hardkey": None}}}}


@pytest.fixture
async def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "FACTORIES", (probe_tools,))
    store = make_store(tmp_path)
    client = await start_client(store)
    yield client, store
    await client.close()


async def _call(client, patch, generation):
    response = await client.post("/mcp", data=call_probe(patch, generation), headers=HEADERS)
    assert response.status == 200
    result = (await response.json())["result"]
    text = result["content"][0]["text"]
    return result["isError"], (text if result["isError"] else json.loads(text))


async def _enable(store, **mcp):
    await store.apply({"mcp": {"write": True, **mcp}})


async def test_refused_while_write_is_off(setup):
    client, store = setup
    failed, message = await _call(client, HARDKEY, store.generation)
    assert failed and "mcp.write" in message
    assert store.config.mapping.keys["v1"].hardkey == "V1"
    assert store.generation == 0


async def test_applies_and_announces_the_new_generation(setup):
    client, store = setup
    await _enable(store)
    events = client.app[BUS_KEY].subscribe()
    failed, result = await _call(client, HARDKEY, store.generation)
    assert not failed
    assert result == {"generation": store.generation, "target": "probe"}
    assert store.config.mapping.keys["v1"].hardkey == "PAUSE"
    assert events.get_nowait() == {"type": "config", "data": {"generation": store.generation}}


async def test_missing_generation_is_refused(setup):
    client, store = setup
    await _enable(store)
    failed, message = await _call(client, HARDKEY, None)
    assert failed and "expected_generation" in message


async def test_stale_generation_names_the_current_one_and_changes_nothing(setup):
    client, store = setup
    await _enable(store)
    stale = store.generation - 1
    failed, message = await _call(client, HARDKEY, stale)
    assert failed and f"Generation ist {store.generation}" in message
    assert store.config.mapping.keys["v1"].hardkey == "V1"


@pytest.mark.parametrize(
    "patch",
    [
        {"mcp": {"write": True}},
        {"web": {"pin_enabled": False}},
        {"ma2": {"host": "10.9.9.9"}},
        {"graph": {"standard_scenarios": "off"}},
        {"graphs": {"standard": {"title": "x"}}},
        {"profiles": {"midicraft-enc": {}}},
        {"mapping": {"bank_select": {"modifier": "x"}}},
        {"mapping": {"device_banks": {"midicraft": {"bank_size": 3}}}},
        {"mapping": {"device_banks": {"midicraft": {"2": {"bank_channel": 3}}}}},
        {"mapping": None},
        {"graphs": None},
    ],
)
async def test_nothing_outside_graphs_and_assignments_is_reachable(setup, patch):
    client, store = setup
    await _enable(store)
    generation = store.generation
    failed, message = await _call(client, patch, generation)
    assert failed and "Außerhalb" in message
    assert store.generation == generation


async def test_invalid_patch_is_refused_with_the_path(setup):
    client, store = setup
    await _enable(store)
    failed, message = await _call(client, {"mapping": {"keys": {"nope_not_a_control": {"hardkey": "PAUSE"}}}}, store.generation)
    assert failed and message.startswith("Ungültig")


async def test_free_command_needs_allow_commands(setup):
    client, store = setup
    await _enable(store)
    failed, message = await _call(client, COMMAND, store.generation)
    assert failed and "mcp.allow_commands" in message and "mapping.keys.v1" in message
    assert store.config.mapping.keys["v1"].command is None


async def test_free_command_is_set_with_allow_commands_and_journaled(setup, caplog):
    client, store = setup
    await _enable(store, allow_commands=True)
    with caplog.at_level(logging.INFO, logger="ma2pi.mcp"):
        failed, _ = await _call(client, COMMAND, store.generation)
    assert not failed
    assert store.config.mapping.keys["v1"].command == "Go Exec 1.1"
    line = next(r.getMessage() for r in caplog.records if r.name == "ma2pi.mcp")
    assert "probe_write" in line and "probe" in line and "'Go Exec 1.1'" in line and "mapping.keys.v1" in line


async def test_unchanged_command_does_not_need_the_switch(setup):
    client, store = setup
    await _enable(store, allow_commands=True)
    await _call(client, COMMAND, store.generation)
    await store.apply({"mcp": {"allow_commands": False}})
    failed, _ = await _call(client, {"mapping": {"keys": {"v2": {"hardkey": "PAUSE"}}}}, store.generation)
    assert not failed
    assert store.config.mapping.keys["v1"].command == "Go Exec 1.1"


async def test_removing_a_command_is_allowed_without_the_switch(setup):
    client, store = setup
    await _enable(store, allow_commands=True)
    await _call(client, COMMAND, store.generation)
    await store.apply({"mcp": {"allow_commands": False}})
    failed, _ = await _call(client, {"mapping": {"keys": {"v1": None}}}, store.generation)
    assert not failed
    assert "v1" not in store.config.mapping.keys


async def test_command_node_in_a_graph_needs_the_switch(setup):
    client, store = setup
    await _enable(store)
    graph = {
        "graphs": {
            "cmd": {
                "title": "Befehl",
                "nodes": {
                    "in": {"type": "input.control", "control": "asl_click_1", "consume": False},
                    "go": {"type": "ma.command", "text": "Go Exec 1.1"},
                },
                "wires": {"go.in": "in.pressed"},
            }
        }
    }
    failed, message = await _call(client, graph, store.generation)
    assert failed and "graphs.cmd.nodes.go" in message
    assert "cmd" not in store.config.graphs


def test_violations_accepts_assignments_and_graphs():
    patch = {
        "graphs": {"mine": {"title": "x"}},
        "mapping": {
            "keys": {"v1": None},
            "encoders": [],
            "device_banks": {"midicraft": {"2": {"keys": {}, "playbacks": {}, "encoders": []}}},
        },
    }
    assert violations(patch) == []


def test_violations_allow_osc_setup_and_refuse_command_rows():
    assert violations({"osc": {"enabled": True, "msc": {"mode": "exec_page", "protocols": ["cue"]}}}) == []
    refused = violations({"osc": {"routes": [], "allow_commands": True, "msc": {"page": "2"}}})
    assert refused == ["osc.routes", "osc.allow_commands", "osc.msc.page"]


async def test_commands_of_finds_keys_banks_and_graph_nodes(setup):
    client, store = setup
    await _enable(store, allow_commands=True)
    await _call(client, COMMAND, store.generation)
    await store.apply(
        {
            "graphs": {
                "cmd": {
                    "title": "Befehl",
                    "nodes": {
                        "in": {"type": "input.control", "control": "asl_click_1", "consume": False},
                        "go": {"type": "ma.command", "text": "Off Exec 2"},
                    },
                    "wires": {"go.in": "in.pressed"},
                }
            }
        }
    )
    assert commands_of(store.config) == {
        "mapping.keys.v1": "Go Exec 1.1",
        "graphs.cmd.nodes.go": "Off Exec 2",
    }


async def test_command_in_a_bank_layer_needs_the_switch(setup):
    client, store = setup
    await _enable(store)
    patch = {
        "mapping": {
            "device_banks": {"midicraft-enc": {"2": {"keys": {"mc_click_1": {"command": "Go Exec 1.1"}}}}}
        }
    }
    failed, message = await _call(client, patch, store.generation)
    assert failed and "mcp.allow_commands" in message
    assert "mapping.device_banks.midicraft-enc.2.keys.mc_click_1" in message
