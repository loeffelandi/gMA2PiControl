"""Read-only MCP wiring tools: overview, node types, examples and graph read."""

from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from ma2pi.graph.nodes import NODE_TYPES
from ma2pi.graph.runtime import GraphRuntime
from ma2pi.graph.validate import validate_config
from ma2pi.graph.watch import GraphWatch
from ma2pi.mcp.context import ToolContext
from ma2pi.mcp.protocol import ToolError
from ma2pi.mcp.tools import wiring_read_tools
from ma2pi.web import create_app
from ma2pi.web.routes.graph import nodes_payload

from .graph_helpers import graph_config, make_graph
from .test_graph_nodes import ctrl
from .test_graph_templates import _software

FIXTURE = Path(__file__).parent.parent / "web" / "src" / "lib" / "graph" / "templates.fixture.json"


def _app(config, **kwargs):
    return create_app(config, dist_dir=Path("/nonexistent"), **kwargs)


def _tools(config, **kwargs):
    ctx = ToolContext(_app(config, **kwargs))
    return {tool.name: tool for tool in wiring_read_tools(ctx)}, ctx


def test_wiring_read_tools_are_read_only(config):
    tools = wiring_read_tools(ToolContext(_app(config)))
    assert [tool.name for tool in tools] == [
        "wiring_overview",
        "wiring_node_types",
        "wiring_examples",
        "wiring_get_graph",
    ]
    assert all(tool.read_only for tool in tools)


def _layers(make_config, **extra):
    return graph_config(
        make_config,
        {
            "layers": make_graph(
                {"k": ctrl("asl_click_1"), "t": {"type": "state.toggle"}},
                {"t.toggle": "k.pressed"},
                title="Ebenen",
            )
        },
        **extra,
    )


async def test_overview_lists_graphs_active_and_generation(make_config):
    config = _layers(make_config)
    runtime = GraphRuntime()
    runtime.load(config, validate_config(config), 0.0)
    tools, _ = _tools(config, graph_watch=GraphWatch(runtime))
    payload = await tools["wiring_overview"].handler({})
    assert payload["active"] == "layers"
    assert "standard_scenarios" not in payload
    assert isinstance(payload["generation"], int)
    assert payload["rules"]
    standard = next(graph for graph in payload["graphs"] if graph["id"] == "standard")
    assert standard["title"] == "Standard"
    assert standard["read_only"] is True
    assert "enabled" not in standard and standard["active"] is False
    layers = next(graph for graph in payload["graphs"] if graph["id"] == "layers")
    assert layers["title"] == "Ebenen"
    assert "enabled" not in layers
    assert layers["active"] is True
    assert layers["fault"] is None


async def test_node_types_short_list_omits_parameters(config):
    tools, _ = _tools(config)
    payload = await tools["wiring_node_types"].handler({})
    assert payload["types"]
    for item in payload["types"]:
        assert set(item) == {"id", "category", "kind", "label", "help"}
        assert "params" not in item
        assert "port_rules" not in item
        assert "ports" not in item


async def test_node_types_full_form_matches_api_catalog(config):
    tools, _ = _tools(config)
    payload = await tools["wiring_node_types"].handler({"types": ["route.switch"]})
    catalog = nodes_payload()
    expected = next(item for item in catalog["types"] if item["id"] == "route.switch")
    assert payload["types"] == [expected]
    assert payload["signals"] == catalog["signals"]
    assert "params" in payload["types"][0]
    assert "port_rules" in payload["types"][0]


async def test_examples_include_layer_key_with_controls(config):
    tools, _ = _tools(config)
    payload = await tools["wiring_examples"].handler({})
    layer = next(item for item in payload["examples"] if item["id"] == "layer-key")
    assert layer["title"] == "Zweitbelegung per Ebenen-Taste"
    assert layer["graph"]["nodes"]
    assert layer["graph"]["wires"]
    assert "asl_click_1" in layer["controls"]
    assert "asl_click_2" in layer["controls"]


def test_examples_json_matches_editor_fixture():
    packaged = json.loads(files("ma2pi.mcp").joinpath("examples.json").read_text(encoding="utf-8"))
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert packaged == fixture


@pytest.mark.parametrize("template_id", sorted(json.loads(FIXTURE.read_text(encoding="utf-8"))))
def test_example_is_accepted_by_graph_validation(make_config, template_id):
    templates = json.loads(files("ma2pi.mcp").joinpath("examples.json").read_text(encoding="utf-8"))
    template = templates[template_id]
    missing = [node for node in template["requires"] if node not in NODE_TYPES]
    if missing:
        pytest.skip(f"Knotentyp fehlt noch: {', '.join(missing)}")
    config = graph_config(_software(make_config), {"t": template["graph"]})
    assert config.graphs["t"].nodes


async def test_get_graph_returns_stored_graph_with_ports_and_generation(make_config):
    config = _layers(make_config)
    tools, _ = _tools(config)
    payload = await tools["wiring_get_graph"].handler({"graph": "layers"})
    assert payload["id"] == "layers"
    assert payload["active"] is True
    assert payload["graph"]["title"] == "Ebenen"
    assert "enabled" not in payload["graph"]
    assert payload["graph"]["nodes"]["k"]["type"] == "input.control"
    assert payload["graph"]["nodes"]["k"]["control"] == "asl_click_1"
    assert payload["graph"]["wires"]["t.toggle"] == "k.pressed"
    assert "held" in {port["name"] for port in payload["ports"]["k"]}
    assert "toggle" in {port["name"] for port in payload["ports"]["t"]}
    assert isinstance(payload["generation"], int)


async def test_get_graph_standard_matches_api(make_config):
    config = _layers(make_config, standard="on")
    app = _app(config)
    tools, _ = _tools(config)
    payload = await tools["wiring_get_graph"].handler({"graph": "standard"})
    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        api = await (await client.get("/api/graph/standard")).json()
    finally:
        await client.close()
    assert payload["graph"] == api["graph"]
    assert payload["active"] == api["active"]
    assert payload["notes"] == api["notes"]
    assert payload["settings"] == api["settings"]
    assert payload["read_only"] is True
    assert payload["ports"]


async def test_get_graph_inactive_stored_graph_is_not_active(make_config):
    config = _layers(make_config, standard="on")
    tools, _ = _tools(config)
    payload = await tools["wiring_get_graph"].handler({"graph": "layers"})
    assert payload["id"] == "layers"
    assert payload["active"] is False


async def test_get_graph_unknown_id_is_rejected(config):
    tools, _ = _tools(config)
    with pytest.raises(ToolError, match="nicht geladen"):
        await tools["wiring_get_graph"].handler({"graph": "does-not-exist"})


async def test_overview_standard_row_follows_graph_active(make_config):
    config = graph_config(make_config, {}, standard="on")
    tools, _ = _tools(config)
    payload = await tools["wiring_overview"].handler({})
    assert payload["active"] == "standard"
    standard = next(graph for graph in payload["graphs"] if graph["id"] == "standard")
    assert "enabled" not in standard and standard["active"] is True
    assert standard["fault"] is None and standard["read_only"] is True
