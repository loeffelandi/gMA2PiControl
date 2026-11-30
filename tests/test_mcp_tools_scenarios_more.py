"""MCP scenario tools: list, activate, write boundary and tagged responses."""

from __future__ import annotations

import copy
import logging

import pytest
import tomlkit

from ma2pi.config import load_config
from ma2pi.config_store import ConfigPaths, create_scenario
from ma2pi.mapping import MappingEngine
from ma2pi.mcp.boundary import violations
from ma2pi.mcp.protocol import ToolError
from ma2pi.mcp.tools import mapping_tools, scenario_tools, wiring_read_tools
from ma2pi.mcp.tools.wiring_write import wiring_validate_tools, wiring_write_tools
from ma2pi.runtime import ConfigStore

from .conftest import NullSink
from .mcp_helpers import context, make_store, start_client

ENC = "midicraft-enc"
HOLD = {
    "title": "Halten",
    "nodes": {
        "key": {"type": "input.control", "control": "v1", "consume": True},
        "go": {"type": "ma.hardkey", "hardkey": "GO_PLUS"},
    },
    "wires": {"go.in": "key.held"},
}


async def _setup(tmp_path, *, extra: bool = False):
    store = make_store(tmp_path)
    if extra:
        await create_scenario(store, "show", "Show")
    client = await start_client(store)
    ctx = context(client)
    tools = {
        tool.name: tool
        for tool in (
            *scenario_tools(ctx),
            *mapping_tools(ctx),
            *wiring_read_tools(ctx),
            *wiring_validate_tools(ctx),
            *wiring_write_tools(ctx),
        )
    }
    return client, store, tools


def _unmanaged(tmp_path, raw_config) -> ConfigStore:
    paths = ConfigPaths(state_dir=tmp_path / "state", etc_dir=tmp_path / "etc")
    paths.state_dir.mkdir()
    document = copy.deepcopy(raw_config)
    document["web"]["pin_enabled"] = False
    paths.config.write_text(tomlkit.dumps(document), encoding="utf-8")
    config = load_config(paths.config)
    return ConfigStore(config, MappingEngine(config, NullSink()), paths)


async def _raises(tool, arguments, *needles):
    with pytest.raises(ToolError) as raised:
        await tool.handler(arguments)
    message = str(raised.value)
    for needle in needles:
        assert needle in message
    return message


async def _enable(store):
    await store.apply({"mcp": {"write": True}})


def _assign(store, **extra):
    return {
        "device": ENC,
        "control": "mc_click_2",
        "scope": "global",
        "action": "hardkey",
        "hardkey": "PAUSE",
        "expected_generation": store.generation,
        **extra,
    }


@pytest.fixture
async def setup(tmp_path):
    client, store, tools = await _setup(tmp_path, extra=True)
    yield client, store, tools
    await client.close()


@pytest.fixture
async def unmanaged(tmp_path, raw_config):
    store = _unmanaged(tmp_path, raw_config)
    client = await start_client(store)
    tools = {tool.name: tool for tool in scenario_tools(context(client))}
    yield client, store, tools
    await client.close()


def test_tools_in_fixed_order_with_read_only_flags(setup):
    _, _, tools = setup
    assert [name for name in tools if name.startswith("scenario_")] == [
        "scenario_list",
        "scenario_activate",
    ]
    assert tools["scenario_list"].read_only is True
    assert tools["scenario_activate"].read_only is False


async def test_list_names_the_active_scenario(setup):
    _, store, tools = setup
    payload = await tools["scenario_list"].handler({})
    assert payload["managed"] is True
    assert payload["active"] == "standard"
    assert payload["generation"] == store.generation
    by_id = {item["id"]: item["title"] for item in payload["scenarios"]}
    assert by_id["standard"]
    assert by_id["show"] == "Show"


async def test_activate_is_refused_while_write_is_off(setup):
    _, store, tools = setup
    await _raises(
        tools["scenario_activate"],
        {"scenario": "show", "expected_generation": store.generation},
        "mcp.write",
    )
    assert store.config.scenario.active == "standard"


async def test_activate_is_refused_when_generation_is_stale(setup):
    _, store, tools = setup
    await _enable(store)
    await _raises(
        tools["scenario_activate"],
        {"scenario": "show", "expected_generation": 0},
        "Veraltet",
        str(store.generation),
    )
    assert store.config.scenario.active == "standard"


async def test_activate_unknown_id_is_a_tool_error(setup):
    _, store, tools = setup
    await _enable(store)
    await _raises(
        tools["scenario_activate"],
        {"scenario": "gibtsnicht", "expected_generation": store.generation},
        "gibtsnicht",
    )
    assert store.config.scenario.active == "standard"


async def test_activate_switches_and_journals_the_id(setup, caplog):
    _, store, tools = setup
    await _enable(store)
    with caplog.at_level(logging.INFO, logger="ma2pi.mcp"):
        result = await tools["scenario_activate"].handler(
            {"scenario": "show", "expected_generation": store.generation}
        )
    assert result["saved"] is True
    assert result["scenario"] == "show"
    assert result["generation"] == store.generation
    assert store.config.scenario.active == "show"
    line = next(
        record.getMessage() for record in caplog.records if record.name == "ma2pi.mcp"
    )
    assert "scenario_activate" in line and "show" in line


async def test_mapping_and_wiring_responses_name_the_active_scenario(setup):
    _, store, tools = setup
    active = store.config.scenario.active
    listed = await tools["mapping_get"].handler({"device": ENC})
    assert listed["scenario"] == active
    preview = await tools["mapping_validate"].handler(
        {k: v for k, v in _assign(store).items() if k != "expected_generation"}
    )
    assert preview["scenario"] == active
    overview = await tools["wiring_overview"].handler({})
    assert overview["scenario"] == active
    graph = await tools["wiring_get_graph"].handler({"graph": "standard"})
    assert graph["scenario"] == active
    checked = await tools["wiring_validate"].handler({"graph": "hold", "draft": HOLD})
    assert checked["scenario"] == active


async def test_mapping_assign_cannot_patch_scenario(setup):
    _, store, tools = setup
    await _enable(store)
    payload = await tools["mapping_assign"].handler(_assign(store))
    assert payload["saved"] is True
    assert payload["scenario"] == "standard"
    assert "scenario" not in payload["patch"]
    assert store.config.scenario.active == "standard"


async def test_wiring_save_cannot_patch_scenario(setup):
    _, store, tools = setup
    await _enable(store)
    payload = await tools["wiring_save_graph"].handler(
        {"graph": "hold", "draft": HOLD, "expected_generation": store.generation}
    )
    assert payload["saved"] is True
    assert payload["scenario"] == "standard"
    assert store.config.scenario.active == "standard"


def test_scenario_patch_is_outside_the_write_boundary():
    assert violations({"scenario": {"active": "show"}}) == ["scenario"]
    mixed = {"mapping": {"keys": {"v1": None}}, "scenario": {"active": "show"}}
    assert violations(mixed) == ["scenario"]


async def test_unmanaged_list_is_the_implicit_standard(unmanaged):
    _, store, tools = unmanaged
    payload = await tools["scenario_list"].handler({})
    assert payload["managed"] is False
    assert payload["active"] == "standard"
    assert payload["generation"] == store.generation
    assert payload["scenarios"] == [{"id": "standard", "title": "Standard"}]


async def test_unmanaged_activate_of_another_id_is_refused(unmanaged):
    _, store, tools = unmanaged
    await _enable(store)
    await _raises(
        tools["scenario_activate"],
        {"scenario": "show", "expected_generation": store.generation},
        "nicht in Szenarien aufgeteilt",
        "standard",
    )
    assert store.config.scenario.active == "standard"
