"""MCP can read and set the OSC receiver without touching command rows."""

from __future__ import annotations

import pytest

from ma2pi.mcp.tools import osc_tools

from .mcp_helpers import context, make_store, start_client


@pytest.fixture
async def setup(tmp_path):
    store = make_store(tmp_path)
    client = await start_client(store)
    tools = {tool.name: tool for tool in osc_tools(context(client))}
    yield client, store, tools
    await client.close()


async def test_setup_enables_exec_page_translation(setup):
    _client, store, tools = setup
    await store.apply({"mcp": {"write": True}})
    before = await tools["osc_get"].handler({})
    result = await tools["osc_setup"].handler(
        {
            "expected_generation": before["generation"],
            "enabled": True,
            "msc_enabled": True,
            "mode": "exec_page",
            "protocols": ["cue"],
            "msc_port": 6004,
        }
    )
    assert result["generation"] == store.generation
    assert result["osc"]["enabled"] is True
    assert result["osc"]["msc"] == {
        "enabled": True,
        "host": None,
        "port": 6004,
        "mode": "exec_page",
        "protocols": ["cue"],
    }
    assert store.config.osc.routes == ()
    assert store.config.osc.allow_commands is False
