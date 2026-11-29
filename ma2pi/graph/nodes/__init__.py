"""The node type registry: one list for validation, runtime and catalog."""

from __future__ import annotations

from ..types import NodeType
from . import display, effects, logic, route, sources, state

NODE_TYPES: dict[str, NodeType] = {
    node.id: node
    for module in (sources, logic, state, route, effects, display)
    for node in module.NODES
}


def node_type(type_id: str) -> NodeType | None:
    return NODE_TYPES.get(type_id)
