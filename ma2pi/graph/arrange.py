"""Tidy graph layout, the same rules as ``arrange`` in ``web/src/lib/graph/layout.ts``.

Columns follow wire depth (inputs on the left, outputs on the right).  Inside a
later column a node sits level with the nodes that feed it.  The first column
keeps the current order, using ``y`` when a node already has one.  Nothing in
this module imports the web app: port counts come from the Python node catalog.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from .nodes import node_type
from .types import IN, OUT

NODE_WIDTH = 246
HEADER_HEIGHT = 42
DETAIL_HEIGHT = 22
PORTS_TOP = HEADER_HEIGHT + DETAIL_HEIGHT
ROW_HEIGHT = 24
BOTTOM_PAD = 6
COLUMN_GAP = 110
ROW_GAP = 24
GRID = 20
_ORIGIN = 40

_SKIP = frozenset({"type", "x", "y"})


def node_height(inputs: int, outputs: int) -> int:
    """Height of a node from its port rows, matching the editor."""

    return PORTS_TOP + max(1, inputs, outputs) * ROW_HEIGHT + BOTTOM_PAD


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def has_position(node: Mapping[str, Any]) -> bool:
    """True when the node already carries both ``x`` and ``y`` as numbers."""

    return _number(node.get("x")) is not None and _number(node.get("y")) is not None


def _params(node: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in node.items() if key not in _SKIP}


def _height(node: Mapping[str, Any]) -> int:
    kind = node_type(str(node.get("type") or ""))
    if kind is None:
        return node_height(0, 0)
    # Same as the editor catalog: unset parameters take their defaults, then ports_for.
    params = {**kind.defaults(), **_params(node)}
    ports = kind.ports_for(params)
    inputs = sum(port.direction == IN for port in ports)
    outputs = sum(port.direction == OUT for port in ports)
    return node_height(inputs, outputs)


def _parse_ref(ref: object) -> tuple[str, str] | None:
    if not isinstance(ref, str):
        return None
    dot = ref.find(".")
    if dot <= 0 or dot == len(ref) - 1:
        return None
    return ref[:dot], ref[dot + 1 :]


def _sources_of(
    nodes: Mapping[str, Mapping[str, Any]], wires: Mapping[str, Any]
) -> dict[str, list[str]]:
    sources: dict[str, list[str]] = {node_id: [] for node_id in nodes}
    for target, source in wires.items():
        to = _parse_ref(target)
        frm = _parse_ref(source)
        if to and frm and to[0] in sources and frm[0] in sources and to[0] != frm[0]:
            sources[to[0]].append(frm[0])
    return sources


def _depths(sources: Mapping[str, list[str]]) -> dict[str, int]:
    """Longest chain of wires into each node; a loop is cut where it closes."""

    result: dict[str, int] = {}
    visiting: set[str] = set()

    def depth(node_id: str) -> int:
        if node_id in result:
            return result[node_id]
        if node_id in visiting:
            return 0
        visiting.add(node_id)
        # No inputs → -1, then +1, so a source sits in column 0.  A single
        # argument to ``max`` would be iterated, so this stays a running pair.
        best = -1
        for source in sources[node_id]:
            best = max(best, depth(source))
        value = best + 1
        visiting.remove(node_id)
        result[node_id] = value
        return value

    for node_id in sources:
        depth(node_id)
    return result


def _y_key(node: Mapping[str, Any]) -> float:
    value = _number(node.get("y")) if "y" in node else None
    return 0.0 if value is None else value


def arrange(
    nodes: Mapping[str, Mapping[str, Any]],
    wires: Mapping[str, Any],
) -> dict[str, tuple[int, int]]:
    """Positions for every node: ``{id: (x, y)}``, origin at (40, 40), grid 20 on ``y``."""

    sources = _sources_of(nodes, wires)
    depth = _depths(sources)
    order = list(nodes)
    index = {node_id: place for place, node_id in enumerate(order)}
    columns: dict[int, list[str]] = {}
    for node_id in order:
        columns.setdefault(depth.get(node_id, 0), []).append(node_id)

    centre: dict[str, float] = {}
    result: dict[str, tuple[int, int]] = {}
    for column in sorted(columns):
        ids = columns[column]
        wanted: dict[str, float] = {}
        for node_id in ids:
            fed = [source for source in sources[node_id] if source in centre]
            if fed:
                wanted[node_id] = sum(centre[source] for source in fed) / len(fed)
        if column == 0:
            # First column: smaller y first (a missing y counts as 0); equal y keeps order.
            sorted_ids = sorted(ids, key=lambda node_id: (_y_key(nodes[node_id]), index[node_id]))
        else:
            # Later columns follow their sources; unfed nodes go last, in the current order.
            sorted_ids = sorted(
                ids,
                key=lambda node_id, wanted=wanted: (
                    (0, wanted[node_id], index[node_id])
                    if node_id in wanted
                    else (1, 0.0, index[node_id])
                ),
            )
        bottom = float(_ORIGIN)
        for node_id in sorted_ids:
            height = _height(nodes[node_id])
            target = wanted.get(node_id)
            y = bottom if target is None else max(bottom, target - height / 2)
            snapped = math.ceil(y / GRID) * GRID
            result[node_id] = (_ORIGIN + column * (NODE_WIDTH + COLUMN_GAP), snapped)
            centre[node_id] = snapped + height / 2
            bottom = snapped + height + ROW_GAP
    return result
