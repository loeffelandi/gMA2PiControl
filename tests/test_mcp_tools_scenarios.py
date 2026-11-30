"""MCP ``scenario_list`` and ``scenario_activate``."""

from __future__ import annotations

import logging

import pytest

from ma2pi.config_store.scenarios import create_scenario
from ma2pi.mcp.protocol import ToolError
from ma2pi.mcp.tools import mapping_tools, scenario_tools
from ma2pi.mcp.tools.wiring import wiring_read_tools
from ma2pi.mcp.writing import commit

from .mcp_helpers import context, make_store, start_client


@pytest.fixture
async def setup(tmp_path):
    store = make_store(tmp_path)
    client = await start_client(store)
    tools = {tool.name: tool for tool in scenario_tools(context(client))}
    yield client, store, tools
    await client.close()


async def test_list_names_the_active_scenario(setup):
    _, store, tools = setup
    payload = await tools["scenario_list"].handler({})
    assert payload["active"] == store.config.scenario.active
    assert payload["managed"] is True
    assert payload["generation"] == store.generation
    assert any(item["id"] == payload["active"] for item in payload["scenarios"])


async def test_activate_without_write_is_refused(setup):
    _, store, tools = setup
    await create_scenario(store, "show", "Show")
    generation = store.generation
    with pytest.raises(ToolError) as raised:
        await tools["scenario_activate"].handler(
            {"scenario": "show", "expected_generation": generation}
        )
    assert "mcp.write" in str(raised.value)
    assert store.config.scenario.active == "standard"
    assert store.generation == generation


async def test_activate_stale_generation_is_refused(setup):
    _, store, tools = setup
    await store.apply({"mcp": {"write": True}})
    await create_scenario(store, "show", "Show")
    generation = store.generation
    with pytest.raises(ToolError) as raised:
        await tools["scenario_activate"].handler(
            {"scenario": "show", "expected_generation": generation - 1}
        )
    assert f"Generation ist {generation}" in str(raised.value)
    assert store.config.scenario.active == "standard"


async def test_activate_is_journaled_with_the_id(setup, caplog):
    _, store, tools = setup
    await store.apply({"mcp": {"write": True}})
    await create_scenario(store, "show", "Show")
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


async def test_mapping_and_wiring_answers_name_the_active_scenario(setup):
    client, store, _ = setup
    ctx = context(client)
    mapping = {tool.name: tool for tool in mapping_tools(ctx)}
    wiring = {tool.name: tool for tool in wiring_read_tools(ctx)}
    payload = await mapping["mapping_get"].handler({"device": "midicraft-enc"})
    overview = await wiring["wiring_overview"].handler({})
    assert payload["scenario"] == store.config.scenario.active
    assert overview["scenario"] == store.config.scenario.active


async def test_mapping_assign_cannot_patch_scenario(setup):
    client, store, _ = setup
    await store.apply({"mcp": {"write": True}})
    ctx = context(client)
    with pytest.raises(ToolError) as raised:
        await commit(
            ctx,
            tool="mapping_assign",
            target="probe",
            patch={"scenario": {"active": "show"}},
            expected_generation=store.generation,
        )
    assert "Außerhalb" in str(raised.value)
    assert "scenario" in str(raised.value)
    assert store.config.scenario.active == "standard"
