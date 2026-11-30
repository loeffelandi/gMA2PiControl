"""Hand-written MCP JSON-RPC (no aiohttp, no extra dependencies).

Supports revision ``2026-07-28`` (stateless ``server/discover`` plus header
checks) and the handshake revisions ``2025-03-26`` … ``2025-11-25``.  Batch
arrays are accepted only for ``2025-03-26``; later revisions reject them with
``-32600``.  ``ping`` exists only on the handshake revisions (removed in
``2026-07-28``).  A missing ``MCP-Protocol-Version`` header is treated as
``2025-03-26``, as that revision did not define the header.
"""

from __future__ import annotations

import base64
import binascii
import json
import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .. import PRODUCT_NAME, __version__

LOGGER = logging.getLogger(__name__)

PROTOCOL_2026 = "2026-07-28"
PROTOCOL_2025_11 = "2025-11-25"
PROTOCOL_2025_06 = "2025-06-18"
PROTOCOL_2025_03 = "2025-03-26"
SUPPORTED_VERSIONS: tuple[str, ...] = (
    PROTOCOL_2026,
    PROTOCOL_2025_11,
    PROTOCOL_2025_06,
    PROTOCOL_2025_03,
)
_LEGACY_VERSIONS = frozenset(SUPPORTED_VERSIONS[1:])
_FALLBACK_LEGACY = PROTOCOL_2025_11

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
HEADER_MISMATCH = -32020
UNSUPPORTED_PROTOCOL_VERSION = -32022

_META_VERSION = "io.modelcontextprotocol/protocolVersion"
_META_SERVER_INFO = "io.modelcontextprotocol/serverInfo"
_BASE64_PREFIX = "=?base64?"
_BASE64_SUFFIX = "?="
_DISCOVER_TTL_MS = 3_600_000
_LIST_TTL_MS = 300_000
_CACHE_SCOPE = "public"


@dataclass(frozen=True, slots=True)
class Tool:
    name: str
    title: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]
    read_only: bool = False


class ToolError(Exception):
    """Expected tool rejection with a user-readable message."""


@dataclass(frozen=True, slots=True)
class McpResponse:
    """HTTP status plus JSON-RPC body.  ``body is None`` means no body (202).

    ``body`` is a dict for a single message and a list of dicts for a
    ``2025-03-26`` batch that contained at least one request.
    """

    status: int
    body: dict[str, Any] | list[dict[str, Any]] | None = None


async def handle(
    body: Any,
    headers: Mapping[str, str],
    tools: Sequence[Tool],
) -> McpResponse:
    """Dispatch one already-decoded (or raw JSON) MCP POST body."""

    parsed, error = _parse_body(body)
    if error is not None:
        return error
    version, error = _resolve_version(parsed, headers)
    if error is not None:
        return error
    if isinstance(parsed, list):
        return await _handle_batch(parsed, headers, tools, version)
    return await _handle_object(parsed, headers, tools, version)


def _parse_body(body: Any) -> tuple[Any, McpResponse | None]:
    if isinstance(body, (dict, list)):
        return body, None
    if isinstance(body, (str, bytes, bytearray)):
        try:
            return json.loads(body), None
        except json.JSONDecodeError:
            return None, _error(None, PARSE_ERROR, "Parse error")
    return None, _error(None, INVALID_REQUEST, "Invalid Request")


def _resolve_version(
    parsed: Any, headers: Mapping[str, str]
) -> tuple[str | None, McpResponse | None]:
    requested = _header(headers, "MCP-Protocol-Version")
    req_id = _id_of(parsed) if isinstance(parsed, dict) else None
    if requested is not None and requested not in SUPPORTED_VERSIONS:
        return None, _unsupported(req_id, requested)
    if requested == PROTOCOL_2026:
        return PROTOCOL_2026, None
    if requested in _LEGACY_VERSIONS:
        return requested, None
    meta = _meta_version(parsed) if isinstance(parsed, dict) else None
    if meta == PROTOCOL_2026:
        return None, _error(
            req_id,
            HEADER_MISMATCH,
            "Header mismatch: missing MCP-Protocol-Version header",
        )
    if meta is not None and meta not in SUPPORTED_VERSIONS:
        return None, _unsupported(req_id, meta)
    return PROTOCOL_2025_03, None


async def _handle_batch(
    messages: list[Any],
    headers: Mapping[str, str],
    tools: Sequence[Tool],
    version: str,
) -> McpResponse:
    # Batching was removed after 2025-03-26; only that revision accepts arrays.
    if version != PROTOCOL_2025_03:
        return _error(
            None,
            INVALID_REQUEST,
            f"JSON-RPC batching is not supported in protocol version {version}",
        )
    if not messages:
        return _error(None, INVALID_REQUEST, "Invalid Request")
    replies: list[dict[str, Any]] = []
    for item in messages:
        if not isinstance(item, dict):
            replies.append(_error_body(None, INVALID_REQUEST, "Invalid Request"))
            continue
        response = await _handle_object(item, headers, tools, version)
        if response.body is not None:
            assert isinstance(response.body, dict)
            replies.append(response.body)
    if not replies:
        return McpResponse(202, None)
    return McpResponse(200, replies)


async def _handle_object(
    message: dict[str, Any],
    headers: Mapping[str, str],
    tools: Sequence[Tool],
    version: str,
) -> McpResponse:
    shape = _rpc_shape(message)
    if shape is not None:
        return shape
    req_id = message.get("id") if "id" in message else _MISSING
    notification = req_id is _MISSING
    if notification:
        return McpResponse(202, None)
    if not _is_rpc_id(req_id):
        return _error(None, INVALID_REQUEST, "Invalid Request")
    if version == PROTOCOL_2026:
        mismatch = _validate_modern_headers(message, headers)
        if mismatch is not None:
            return _error(req_id, HEADER_MISMATCH, mismatch)
    method = message["method"]
    allowed = _methods_for(version)
    if method not in allowed:
        return _error(req_id, METHOD_NOT_FOUND, "Method not found", status=404)
    params = message.get("params", {})
    if params is None:
        params = {}
    if not isinstance(params, dict):
        return _error(req_id, INVALID_REQUEST, "Invalid Request")
    modern = version == PROTOCOL_2026
    if method == "server/discover":
        return _ok(req_id, _discover_result(), modern=modern, ttl_ms=_DISCOVER_TTL_MS)
    if method == "initialize":
        return _ok(req_id, _initialize_result(params), modern=False)
    if method == "ping":
        return _ok(req_id, {}, modern=modern)
    if method == "tools/list":
        listed = [_tool_descriptor(tool) for tool in tools]
        return _ok(req_id, {"tools": listed}, modern=modern, ttl_ms=_LIST_TTL_MS)
    return await _call_tool(req_id, params, tools, modern=modern)


def _rpc_shape(message: dict[str, Any]) -> McpResponse | None:
    if message.get("jsonrpc") != "2.0":
        return _error(_id_of(message), INVALID_REQUEST, "Invalid Request")
    method = message.get("method")
    if not isinstance(method, str) or not method:
        return _error(_id_of(message), INVALID_REQUEST, "Invalid Request")
    if "params" in message and message["params"] is not None and not isinstance(
        message["params"], dict
    ):
        return _error(_id_of(message), INVALID_REQUEST, "Invalid Request")
    return None


def _methods_for(version: str) -> frozenset[str]:
    if version == PROTOCOL_2026:
        return frozenset({"server/discover", "tools/list", "tools/call"})
    return frozenset({"initialize", "ping", "tools/list", "tools/call"})


def _validate_modern_headers(message: dict[str, Any], headers: Mapping[str, str]) -> str | None:
    method = message.get("method")
    mcp_method = _header(headers, "Mcp-Method")
    if mcp_method is None:
        return "Header mismatch: missing Mcp-Method header"
    if mcp_method != method:
        return (
            f"Header mismatch: Mcp-Method header value {mcp_method!r} "
            f"does not match body value {method!r}"
        )
    meta = _meta_version(message)
    header_version = _header(headers, "MCP-Protocol-Version")
    if meta != header_version:
        return (
            "Header mismatch: MCP-Protocol-Version header value "
            f"{header_version!r} does not match body value {meta!r}"
        )
    if method != "tools/call":
        return None
    params = message.get("params") if isinstance(message.get("params"), dict) else {}
    body_name = params.get("name") if isinstance(params, dict) else None
    raw_name = _header(headers, "Mcp-Name")
    if raw_name is None:
        return "Header mismatch: missing Mcp-Name header"
    decoded = _decode_header_value(raw_name)
    if decoded is None:
        return "Header mismatch: Mcp-Name header is not valid Base64"
    if decoded != body_name:
        return (
            f"Header mismatch: Mcp-Name header value {decoded!r} "
            f"does not match body value {body_name!r}"
        )
    return None


def _discover_result() -> dict[str, Any]:
    return {
        "supportedVersions": list(SUPPORTED_VERSIONS),
        "capabilities": {"tools": {}},
        "_meta": {_META_SERVER_INFO: _server_info()},
    }


def _initialize_result(params: Mapping[str, Any]) -> dict[str, Any]:
    requested = params.get("protocolVersion")
    negotiated = requested if requested in _LEGACY_VERSIONS else _FALLBACK_LEGACY
    return {
        "protocolVersion": negotiated,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": _server_info(),
    }


def _server_info() -> dict[str, str]:
    return {"name": PRODUCT_NAME, "version": __version__}


def _tool_descriptor(tool: Tool) -> dict[str, Any]:
    return {
        "name": tool.name,
        "title": tool.title,
        "description": tool.description,
        "inputSchema": tool.input_schema,
        "annotations": {"readOnlyHint": tool.read_only},
    }


async def _call_tool(
    req_id: Any,
    params: Mapping[str, Any],
    tools: Sequence[Tool],
    *,
    modern: bool,
) -> McpResponse:
    name = params.get("name")
    if not isinstance(name, str) or not name:
        return _error(req_id, INVALID_PARAMS, "Invalid params: missing tool name", status=200)
    registry = {tool.name: tool for tool in tools}
    tool = registry.get(name)
    if tool is None:
        return _error(req_id, INVALID_PARAMS, f"Unknown tool: {name}", status=200)
    arguments = params.get("arguments", {})
    invalid = _invalid_arguments(tool.input_schema, arguments)
    if invalid is not None:
        return _ok(req_id, _error_tool_result(invalid), modern=modern)
    assert isinstance(arguments, dict)
    try:
        payload = await tool.handler(arguments)
    except ToolError as exc:
        return _ok(req_id, _error_tool_result(str(exc) or "Tool rejected"), modern=modern)
    except Exception as exc:
        LOGGER.exception("MCP tool %s failed", tool.name)
        message = str(exc).strip() or "Internal error"
        if "Traceback" in message:
            message = "Internal error"
        return _ok(req_id, _error_tool_result(message), modern=modern)
    if not isinstance(payload, dict):
        return _ok(req_id, _error_tool_result("Tool returned a non-object result"), modern=modern)
    try:
        text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        LOGGER.exception("MCP tool %s returned non-JSON content", tool.name)
        return _ok(req_id, _error_tool_result("Tool returned non-JSON content"), modern=modern)
    return _ok(
        req_id,
        {
            "content": [{"type": "text", "text": text}],
            "structuredContent": payload,
            "isError": False,
        },
        modern=modern,
    )


def _invalid_arguments(schema: Mapping[str, Any], arguments: Any) -> str | None:
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        return "Invalid arguments: arguments must be an object"
    required = schema.get("required") if isinstance(schema, Mapping) else None
    if isinstance(required, list):
        missing = [name for name in required if not isinstance(name, str) or name not in arguments]
        if missing:
            return f"Invalid arguments: missing required argument {missing[0]!r}"
    properties = schema.get("properties") if isinstance(schema, Mapping) else None
    if isinstance(properties, dict):
        unknown = [name for name in arguments if name not in properties]
        if unknown:
            return f"Invalid arguments: unknown argument {unknown[0]!r}"
    return None


def _error_tool_result(message: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": message}], "isError": True}


def _ok(
    req_id: Any,
    result: dict[str, Any],
    *,
    modern: bool,
    ttl_ms: int | None = None,
) -> McpResponse:
    if modern:
        packed = {"resultType": "complete", **result}
        if ttl_ms is not None:
            packed["ttlMs"] = ttl_ms
            packed["cacheScope"] = _CACHE_SCOPE
        result = packed
    return McpResponse(200, {"jsonrpc": "2.0", "id": req_id, "result": result})


def _unsupported(req_id: Any, requested: str) -> McpResponse:
    return _error(
        req_id,
        UNSUPPORTED_PROTOCOL_VERSION,
        "Unsupported protocol version",
        data={"supported": list(SUPPORTED_VERSIONS), "requested": requested},
    )


def _error(
    req_id: Any,
    code: int,
    message: str,
    *,
    data: Any = None,
    status: int | None = None,
) -> McpResponse:
    if status is None:
        status = 404 if code == METHOD_NOT_FOUND else 400
    return McpResponse(status, _error_body(req_id, code, message, data=data))


def _error_body(req_id: Any, code: int, message: str, *, data: Any = None) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": error}


def _header(headers: Mapping[str, str], name: str) -> str | None:
    target = name.lower()
    for key, value in headers.items():
        if key.lower() == target:
            return value.strip() if isinstance(value, str) else str(value).strip()
    return None


def _decode_header_value(value: str) -> str | None:
    if value.startswith(_BASE64_PREFIX) and value.endswith(_BASE64_SUFFIX):
        payload = value[len(_BASE64_PREFIX) : -len(_BASE64_SUFFIX)]
        try:
            return base64.b64decode(payload, validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError, ValueError):
            return None
    return value


def _meta_version(message: Mapping[str, Any]) -> str | None:
    params = message.get("params")
    if not isinstance(params, dict):
        return None
    meta = params.get("_meta")
    if not isinstance(meta, dict):
        return None
    value = meta.get(_META_VERSION)
    return value if isinstance(value, str) else None


def _is_rpc_id(value: Any) -> bool:
    return isinstance(value, str) or (isinstance(value, int) and not isinstance(value, bool))


def _id_of(message: Mapping[str, Any]) -> Any:
    if "id" not in message:
        return None
    ident = message["id"]
    return ident if ident is None or _is_rpc_id(ident) else None


class _Missing:
    __slots__ = ()


_MISSING = _Missing()
