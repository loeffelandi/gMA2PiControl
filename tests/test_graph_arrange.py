"""Editor arrange, and wiring_save_graph placing nodes that have no coordinates."""

from __future__ import annotations

import copy

import pytest

from ma2pi.graph.arrange import COLUMN_GAP, GRID, NODE_WIDTH, arrange, node_height
from ma2pi.graph.nodes import node_type
from ma2pi.graph.types import IN, OUT
from ma2pi.mcp.tools.wiring_write import wiring_write_tools

from .mcp_helpers import context, make_store, start_client


def _height(type_id: str, **params: object) -> int:
    kind = node_type(type_id)
    assert kind is not None
    ports = kind.ports_for({**kind.defaults(), **params})
    inputs = sum(port.direction == IN for port in ports)
    outputs = sum(port.direction == OUT for port in ports)
    return node_height(inputs, outputs)


def _overlaps(a: tuple[int, int, int], b: tuple[int, int, int]) -> bool:
    ax, ay, ah = a
    bx, by, bh = b
    return ay < by + bh and by < ay + ah and ax < bx + NODE_WIDTH and bx < ax + NODE_WIDTH


def test_chain_uses_deeper_columns_without_overlapping_rows():
    nodes = {
        "inp": {"type": "input.control"},
        "other": {"type": "input.control"},
        "logic": {"type": "logic.not"},
        "led": {"type": "led.set"},
    }
    wires = {"logic.in": "inp.held", "led.on": "logic.out"}
    positions = arrange(nodes, wires)

    assert positions["inp"][0] == positions["other"][0]
    assert positions["inp"][0] < positions["logic"][0] < positions["led"][0]
    assert positions["logic"][0] - positions["inp"][0] == NODE_WIDTH + COLUMN_GAP
    assert positions["led"][0] - positions["logic"][0] == NODE_WIDTH + COLUMN_GAP
    assert all(y % GRID == 0 for _, y in positions.values())

    boxes = {
        node_id: (x, y, _height(nodes[node_id]["type"]))
        for node_id, (x, y) in positions.items()
    }
    for left_id, left in boxes.items():
        for right_id, right in boxes.items():
            if left_id >= right_id:
                continue
            assert not _overlaps(left, right), f"{left_id} / {right_id}"
    # Same column: the two inputs stack, so their y ranges stay apart.
    inp_y, other_y = positions["inp"][1], positions["other"][1]
    assert inp_y + _height("input.control") <= other_y


@pytest.fixture
async def setup(tmp_path):
    store = make_store(tmp_path)
    client = await start_client(store)
    tools = {tool.name: tool for tool in wiring_write_tools(context(client))}
    await store.apply({"mcp": {"write": True}})
    yield store, tools
    await client.close()


async def test_save_keeps_given_coordinates_and_arranges_the_new_node(setup):
    store, tools = setup
    draft = {
        "title": "Angeordnet",
        "nodes": {
            "key": {"type": "input.control", "control": "v1", "consume": True, "x": 10, "y": 20},
            "gate": {"type": "logic.not"},
        },
        "wires": {"gate.in": "key.held"},
    }
    snapshot = copy.deepcopy(draft)
    await tools["wiring_save_graph"].handler(
        {"graph": "chain", "draft": draft, "expected_generation": store.generation}
    )
    assert draft == snapshot
    graph = store.config.graphs["chain"]
    assert (graph.nodes["key"].x, graph.nodes["key"].y) == (10, 20)
    expected = arrange(snapshot["nodes"], snapshot["wires"])
    assert (graph.nodes["key"].x, graph.nodes["key"].y) != expected["key"]
    assert (graph.nodes["gate"].x, graph.nodes["gate"].y) == expected["gate"]
    assert graph.nodes["gate"].x > graph.nodes["key"].x
