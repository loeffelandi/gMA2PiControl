"""Helpers for the MCP tests: a real daemon app with a config store and a probe write tool."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from aiohttp.test_utils import TestClient, TestServer

from ma2pi.config import load_config
from ma2pi.config_store import ConfigPaths
from ma2pi.mapping import MappingEngine
from ma2pi.mcp.context import ToolContext
from ma2pi.mcp.protocol import Tool
from ma2pi.mcp.writing import commit, expected_generation_of
from ma2pi.runtime import ConfigStore
from ma2pi.web import create_app

from .conftest import NullSink, copy_shipped_config

JSON = {"Content-Type": "application/json"}


def make_store(tmp_path: Path) -> ConfigStore:
    paths = ConfigPaths(state_dir=tmp_path / "state", etc_dir=tmp_path / "etc")
    paths.state_dir.mkdir(parents=True)
    copy_shipped_config(paths.config)
    config = load_config(paths.config)
    return ConfigStore(config, MappingEngine(config, NullSink()), paths)


async def start_client(store: ConfigStore) -> TestClient:
    app = create_app(store.config, dist_dir=Path("/nonexistent"), config_store=store)
    client = TestClient(TestServer(app))
    await client.start_server()
    return client


def context(client: TestClient) -> ToolContext:
    return ToolContext(client.app)


def probe_tools(ctx: ToolContext) -> list[Tool]:
    """One write tool that sends its ``patch`` argument through the shared write path."""

    async def write(arguments: dict[str, Any]) -> dict[str, Any]:
        return await commit(
            ctx,
            tool="probe_write",
            target="probe",
            patch=arguments["patch"],
            expected_generation=expected_generation_of(arguments),
        )

    return [
        Tool(
            name="probe_write",
            title="Probe",
            description="Test only.",
            input_schema={"type": "object", "required": ["patch"]},
            handler=write,
        )
    ]


def rpc(method: str, params: dict[str, Any] | None = None, *, ident: int = 1) -> str:
    return json.dumps({"jsonrpc": "2.0", "id": ident, "method": method, "params": params or {}})


def call_probe(patch: dict[str, Any], generation: Any) -> str:
    arguments: dict[str, Any] = {"patch": patch}
    if generation is not None:
        arguments["expected_generation"] = generation
    return rpc("tools/call", {"name": "probe_write", "arguments": arguments})
