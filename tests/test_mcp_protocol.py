"""JSON-RPC layer for the Model Context Protocol (no HTTP route)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from ma2pi import PRODUCT_NAME, __version__
from ma2pi.mcp.protocol import (
    HEADER_MISMATCH,
    INVALID_PARAMS,
    INVALID_REQUEST,
    METHOD_NOT_FOUND,
    PARSE_ERROR,
    PROTOCOL_2025_03,
    PROTOCOL_2025_06,
    PROTOCOL_2025_11,
    PROTOCOL_2026,
    SUPPORTED_VERSIONS,
    UNSUPPORTED_PROTOCOL_VERSION,
    McpResponse,
    Tool,
    ToolError,
    handle,
)

LEGACY_VERSIONS = (PROTOCOL_2025_03, PROTOCOL_2025_06, PROTOCOL_2025_11)


async def _echo(arguments: dict[str, Any]) -> dict[str, Any]:
    return {"echo": arguments.get("text", "")}


async def _boom(_arguments: dict[str, Any]) -> dict[str, Any]:
    raise RuntimeError("secret boom")


async def _reject(_arguments: dict[str, Any]) -> dict[str, Any]:
    raise ToolError("graph unknown")


TOOLS = (
    Tool(
        name="alpha",
        title="Alpha",
        description="First",
        input_schema={"type": "object"},
        handler=_echo,
        read_only=True,
    ),
    Tool(
        name="beta",
        title="Beta",
        description="Second",
        input_schema={
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
        handler=_echo,
        read_only=True,
    ),
    Tool(
        name="boom",
        title="Boom",
        description="Raises",
        input_schema={"type": "object"},
        handler=_boom,
        read_only=True,
    ),
    Tool(
        name="reject",
        title="Reject",
        description="ToolError",
        input_schema={"type": "object"},
        handler=_reject,
        read_only=False,
    ),
)


def _modern_headers(method: str, name: str | None = None) -> dict[str, str]:
    headers = {"MCP-Protocol-Version": PROTOCOL_2026, "Mcp-Method": method}
    if name is not None:
        headers["Mcp-Name"] = name
    return headers


def _modern_body(method: str, req_id: Any = 1, **params: Any) -> dict[str, Any]:
    meta = params.setdefault("_meta", {})
    meta.setdefault("io.modelcontextprotocol/protocolVersion", PROTOCOL_2026)
    return {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}


def _legacy_body(method: str, version: str, req_id: Any = 1, **params: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}


def _error(response: McpResponse) -> dict[str, Any]:
    assert response.body is not None and isinstance(response.body, dict)
    return response.body["error"]


async def test_discover_lists_versions_tools_and_identity() -> None:
    response = await handle(
        _modern_body("server/discover"),
        _modern_headers("server/discover"),
        TOOLS,
    )
    assert response.status == 200
    assert isinstance(response.body, dict)
    result = response.body["result"]
    assert result["resultType"] == "complete"
    assert result["supportedVersions"] == list(SUPPORTED_VERSIONS)
    assert result["capabilities"] == {"tools": {}}
    assert result["_meta"]["io.modelcontextprotocol/serverInfo"] == {
        "name": PRODUCT_NAME,
        "version": __version__,
    }
    assert result["ttlMs"] == 3_600_000
    assert result["cacheScope"] == "public"


@pytest.mark.parametrize("version", LEGACY_VERSIONS)
async def test_initialize_for_each_legacy_revision(version: str) -> None:
    response = await handle(
        _legacy_body(
            "initialize",
            version,
            protocolVersion=version,
            capabilities={},
            clientInfo={"name": "test", "version": "0"},
        ),
        {"MCP-Protocol-Version": version},
        TOOLS,
    )
    assert response.status == 200
    assert isinstance(response.body, dict)
    result = response.body["result"]
    assert result["protocolVersion"] == version
    assert result["capabilities"] == {"tools": {"listChanged": False}}
    assert result["serverInfo"] == {"name": PRODUCT_NAME, "version": __version__}
    assert "resultType" not in result
    assert "Mcp-Session-Id" not in json.dumps(response.body)


async def test_initialize_without_header_uses_2025_03_26() -> None:
    response = await handle(
        _legacy_body("initialize", PROTOCOL_2025_03, protocolVersion=PROTOCOL_2025_03),
        {},
        TOOLS,
    )
    assert response.status == 200
    assert isinstance(response.body, dict)
    assert response.body["result"]["protocolVersion"] == PROTOCOL_2025_03


async def test_initialized_notification_is_accepted_without_body() -> None:
    response = await handle(
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {},
        TOOLS,
    )
    assert response.status == 202
    assert response.body is None


async def test_unknown_version_is_rejected_with_supported_list() -> None:
    response = await handle(
        {"jsonrpc": "2.0", "id": 7, "method": "ping"},
        {"MCP-Protocol-Version": "1900-01-01"},
        TOOLS,
    )
    assert response.status == 400
    error = _error(response)
    assert error["code"] == UNSUPPORTED_PROTOCOL_VERSION
    assert error["data"]["supported"] == list(SUPPORTED_VERSIONS)
    assert error["data"]["requested"] == "1900-01-01"
    assert response.body["id"] == 7


async def test_header_method_mismatch_is_rejected() -> None:
    response = await handle(
        _modern_body("tools/list"),
        _modern_headers("server/discover"),
        TOOLS,
    )
    assert response.status == 400
    error = _error(response)
    assert error["code"] == HEADER_MISMATCH
    assert "Mcp-Method" in error["message"]


async def test_header_name_mismatch_is_rejected() -> None:
    response = await handle(
        _modern_body("tools/call", name="alpha", arguments={}),
        _modern_headers("tools/call", name="beta"),
        TOOLS,
    )
    assert response.status == 400
    assert _error(response)["code"] == HEADER_MISMATCH


async def test_header_names_are_matched_case_insensitively() -> None:
    response = await handle(
        _modern_body("server/discover"),
        {
            "mcp-protocol-version": PROTOCOL_2026,
            "MCP-METHOD": "server/discover",
        },
        TOOLS,
    )
    assert response.status == 200
    assert isinstance(response.body, dict)
    assert response.body["result"]["resultType"] == "complete"


async def test_unknown_method_is_404() -> None:
    response = await handle(
        _modern_body("resources/list"),
        _modern_headers("resources/list"),
        TOOLS,
    )
    assert response.status == 404
    assert _error(response)["code"] == METHOD_NOT_FOUND


async def test_unknown_tool_is_invalid_params() -> None:
    response = await handle(
        _modern_body("tools/call", name="missing", arguments={}),
        _modern_headers("tools/call", name="missing"),
        TOOLS,
    )
    assert response.status == 200
    error = _error(response)
    assert error["code"] == INVALID_PARAMS
    assert "missing" in error["message"]


async def test_tool_exception_is_error_result_without_traceback(caplog) -> None:
    with caplog.at_level("ERROR", logger="ma2pi.mcp.protocol"):
        response = await handle(
            _modern_body("tools/call", name="boom", arguments={}),
            _modern_headers("tools/call", name="boom"),
            TOOLS,
        )
    assert response.status == 200
    assert isinstance(response.body, dict)
    result = response.body["result"]
    assert result["isError"] is True
    text = result["content"][0]["text"]
    assert "Traceback" not in text
    assert "File " not in text
    dumped = json.dumps(response.body)
    assert "Traceback" not in dumped
    assert "boom" in caplog.text


async def test_tool_error_is_error_result() -> None:
    response = await handle(
        _modern_body("tools/call", name="reject", arguments={}),
        _modern_headers("tools/call", name="reject"),
        TOOLS,
    )
    assert response.status == 200
    assert isinstance(response.body, dict)
    result = response.body["result"]
    assert result["isError"] is True
    assert result["content"][0]["text"] == "graph unknown"
    assert "resultType" in result


async def test_invalid_arguments_are_error_result() -> None:
    response = await handle(
        _legacy_body("tools/call", PROTOCOL_2025_11, name="beta", arguments={}),
        {"MCP-Protocol-Version": PROTOCOL_2025_11},
        TOOLS,
    )
    assert response.status == 200
    assert isinstance(response.body, dict)
    result = response.body["result"]
    assert result["isError"] is True
    assert "text" in result["content"][0]["text"]


async def test_unknown_argument_is_an_error_result() -> None:
    response = await handle(
        _legacy_body(
            "tools/call",
            PROTOCOL_2025_11,
            name="beta",
            arguments={"text": "ok", "replace_override_in": 1},
        ),
        {"MCP-Protocol-Version": PROTOCOL_2025_11},
        TOOLS,
    )
    assert response.status == 200
    assert isinstance(response.body, dict)
    result = response.body["result"]
    assert result["isError"] is True
    assert "replace_override_in" in result["content"][0]["text"]


async def test_known_argument_still_runs() -> None:
    response = await handle(
        _legacy_body("tools/call", PROTOCOL_2025_11, name="beta", arguments={"text": "ok"}),
        {"MCP-Protocol-Version": PROTOCOL_2025_11},
        TOOLS,
    )
    assert response.status == 200
    assert isinstance(response.body, dict)
    result = response.body["result"]
    assert result["isError"] is False
    assert "ok" in result["content"][0]["text"]


async def test_tools_list_order_is_stable() -> None:
    headers = _modern_headers("tools/list")
    first = await handle(_modern_body("tools/list"), headers, TOOLS)
    second = await handle(_modern_body("tools/list", req_id=2), headers, TOOLS)
    assert first.status == second.status == 200
    assert isinstance(first.body, dict) and isinstance(second.body, dict)
    names = [tool["name"] for tool in first.body["result"]["tools"]]
    assert names == ["alpha", "beta", "boom", "reject"]
    assert names == [tool["name"] for tool in second.body["result"]["tools"]]
    listed = first.body["result"]["tools"]
    assert listed[0]["annotations"]["readOnlyHint"] is True
    assert listed[-1]["annotations"]["readOnlyHint"] is False
    assert first.body["result"]["resultType"] == "complete"
    assert first.body["result"]["ttlMs"] == 300_000
    assert first.body["result"]["cacheScope"] == "public"


async def test_successful_call_returns_structured_content_and_json_text() -> None:
    response = await handle(
        _modern_body("tools/call", name="beta", arguments={"text": "hi"}),
        _modern_headers("tools/call", name="beta"),
        TOOLS,
    )
    assert response.status == 200
    assert isinstance(response.body, dict)
    result = response.body["result"]
    assert result["isError"] is False
    assert result["structuredContent"] == {"echo": "hi"}
    assert json.loads(result["content"][0]["text"]) == {"echo": "hi"}


async def test_legacy_ping() -> None:
    response = await handle(
        {"jsonrpc": "2.0", "id": 1, "method": "ping"},
        {"MCP-Protocol-Version": PROTOCOL_2025_06},
        TOOLS,
    )
    assert response.status == 200
    assert isinstance(response.body, dict)
    assert response.body["result"] == {}


async def test_ping_is_unknown_on_2026() -> None:
    response = await handle(
        _modern_body("ping"),
        _modern_headers("ping"),
        TOOLS,
    )
    assert response.status == 404
    assert _error(response)["code"] == METHOD_NOT_FOUND


async def test_batch_accepted_only_on_2025_03_26() -> None:
    """JSON-RPC batches exist only in 2025-03-26; later revisions reject them."""

    batch = [
        {"jsonrpc": "2.0", "id": 1, "method": "ping"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
    ]
    accepted = await handle(batch, {"MCP-Protocol-Version": PROTOCOL_2025_03}, TOOLS)
    assert accepted.status == 200
    assert isinstance(accepted.body, list)
    assert [item["id"] for item in accepted.body] == [1, 2]
    assert accepted.body[0]["result"] == {}
    assert [tool["name"] for tool in accepted.body[1]["result"]["tools"]][0] == "alpha"

    rejected = await handle(batch, {"MCP-Protocol-Version": PROTOCOL_2025_11}, TOOLS)
    assert rejected.status == 400
    assert _error(rejected)["code"] == INVALID_REQUEST
    assert "batching" in _error(rejected)["message"]

    modern = await handle(batch, _modern_headers("tools/list"), TOOLS)
    assert modern.status == 400
    assert _error(modern)["code"] == INVALID_REQUEST


async def test_batch_of_notifications_is_202() -> None:
    response = await handle(
        [
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "method": "notifications/cancelled"},
        ],
        {},
        TOOLS,
    )
    assert response.status == 202
    assert response.body is None


async def test_parse_error_and_invalid_request() -> None:
    parsed = await handle("{", {}, TOOLS)
    assert parsed.status == 400
    assert _error(parsed)["code"] == PARSE_ERROR
    assert parsed.body["id"] is None

    invalid = await handle(42, {}, TOOLS)
    assert invalid.status == 400
    assert _error(invalid)["code"] == INVALID_REQUEST

    bad_rpc = await handle({"jsonrpc": "1.0", "id": 1, "method": "ping"}, {}, TOOLS)
    assert bad_rpc.status == 400
    assert _error(bad_rpc)["code"] == INVALID_REQUEST
