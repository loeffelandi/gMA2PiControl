"""``POST /mcp``: access rules, content type, methods and the OAuth probe paths."""

from __future__ import annotations

import pytest

from ma2pi.mcp import registry
from ma2pi.web.keys import CONFIG_STORE_KEY

from .mcp_helpers import JSON, make_store, rpc, start_client

TOKEN = "0123456789abcdef"
PING = rpc("ping")
LEGACY = {**JSON, "MCP-Protocol-Version": "2025-06-18"}


@pytest.fixture
async def client(tmp_path):
    store = make_store(tmp_path)
    client = await start_client(store)
    yield client
    await client.close()


async def _status(client, *, headers=LEGACY, body=PING) -> int:
    response = await client.post("/mcp", data=body, headers=headers)
    return response.status


async def test_open_without_pin_and_token(client):
    response = await client.post("/mcp", data=PING, headers=LEGACY)
    assert response.status == 200
    assert response.content_type == "application/json"
    assert (await response.json())["result"] == {}


async def test_token_set_requires_bearer(client):
    await client.app[CONFIG_STORE_KEY].apply({"mcp": {"token": TOKEN}})
    assert await _status(client) == 401
    assert await _status(client, headers={**LEGACY, "Authorization": "Bearer wrong-wrong-wrong"}) == 401
    assert await _status(client, headers={**LEGACY, "Authorization": f"Basic {TOKEN}"}) == 401
    assert await _status(client, headers={**LEGACY, "Authorization": f"Bearer {TOKEN}"}) == 200


async def test_token_denial_names_the_scheme_but_not_the_token(client):
    await client.app[CONFIG_STORE_KEY].apply({"mcp": {"token": TOKEN}})
    response = await client.post("/mcp", data=PING, headers=LEGACY)
    assert response.headers["WWW-Authenticate"].startswith("Bearer")
    assert TOKEN not in await response.text()


async def test_pin_without_token_is_locked(client):
    await client.app[CONFIG_STORE_KEY].apply({"web": {"pin_enabled": True, "pin": "123456"}})
    response = await client.post("/mcp", data=PING, headers=LEGACY)
    assert response.status == 401
    assert "mcp.token" in (await response.json())["detail"]


async def test_pin_with_token_accepts_bearer_without_cookie(client):
    await client.app[CONFIG_STORE_KEY].apply(
        {"web": {"pin_enabled": True, "pin": "123456"}, "mcp": {"token": TOKEN}}
    )
    assert await _status(client, headers={**LEGACY, "Authorization": f"Bearer {TOKEN}"}) == 200


async def test_foreign_origin_is_refused(client):
    response = await client.post("/mcp", data=PING, headers={**LEGACY, "Origin": "http://evil.example"})
    assert response.status == 403


async def test_wrong_content_type_is_415(client):
    response = await client.post("/mcp", data=PING, headers={"Content-Type": "text/plain"})
    assert response.status == 415


async def test_notification_is_202_without_body(client):
    body = '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    response = await client.post("/mcp", data=body, headers=LEGACY)
    assert response.status == 202
    assert await response.read() == b""


@pytest.mark.parametrize("method", ["GET", "DELETE"])
async def test_other_methods_are_405(client, method):
    response = await client.request(method, "/mcp")
    assert response.status == 405
    assert response.headers["Allow"] == "POST"


@pytest.mark.parametrize("path", ["/.well-known/oauth-protected-resource", "/.well-known/oauth-authorization-server"])
async def test_oauth_probe_paths_are_404_not_the_spa(client, path):
    response = await client.get(path)
    assert response.status == 404
    assert response.content_type == "application/json"


async def test_tools_list_comes_from_the_registry(client, monkeypatch):
    from .mcp_helpers import probe_tools

    monkeypatch.setattr(registry, "FACTORIES", (probe_tools,))
    response = await client.post("/mcp", data=rpc("tools/list"), headers=LEGACY)
    names = [tool["name"] for tool in (await response.json())["result"]["tools"]]
    assert names == ["probe_write"]


async def test_registry_lists_the_tools_in_order_and_one_runs_over_http(client):
    response = await client.post("/mcp", data=rpc("tools/list"), headers=LEGACY)
    tools = (await response.json())["result"]["tools"]
    assert [tool["name"] for tool in tools] == [
        "ma2pi_status",
        "ma2pi_controls",
        "ma2pi_hardkeys",
        "scenario_list",
        "scenario_activate",
        "mapping_get",
        "mapping_validate",
        "mapping_assign",
        "mapping_clear",
        "wiring_overview",
        "wiring_node_types",
        "wiring_examples",
        "wiring_get_graph",
        "wiring_validate",
        "wiring_observe",
        "wiring_save_graph",
        "wiring_set_enabled",
        "wiring_delete_graph",
    ]
    writers = {
        "scenario_activate",
        "mapping_assign",
        "mapping_clear",
        "wiring_save_graph",
        "wiring_set_enabled",
        "wiring_delete_graph",
    }
    assert {tool["name"] for tool in tools if not tool["annotations"]["readOnlyHint"]} == writers
    call = rpc("tools/call", {"name": "ma2pi_hardkeys", "arguments": {}})
    result = (await (await client.post("/mcp", data=call, headers=LEGACY)).json())["result"]
    assert result["isError"] is False
    assert result["structuredContent"]["names"]


async def test_tools_list_is_the_same_whatever_the_switches_say(tmp_path):
    from .mcp_helpers import make_store, start_client

    store = make_store(tmp_path)
    client = await start_client(store)
    try:
        async def listed():
            response = await client.post("/mcp", data=rpc("tools/list"), headers=LEGACY)
            return (await response.json())["result"]["tools"]

        off = await listed()
        await store.apply({"mcp": {"write": True, "allow_commands": True}})
        on = await listed()
        again = await listed()
    finally:
        await client.close()
    assert len(off) == 18
    assert [tool["name"] for tool in off] == [tool["name"] for tool in on] == [tool["name"] for tool in again]
    assert off == on
