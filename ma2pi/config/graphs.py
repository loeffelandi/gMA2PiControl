"""``[graph]`` and ``[graphs.<id>]``: the signal graphs (ADR-0031).

This module only reads the *shape*: ids, node tables and wires.  Whether a
node type exists, its parameters are in range and the wires fit together is
decided by ``ma2pi.graph.validate`` (called from the cross checks), because
that needs the node registry.

``[graph] active`` names the one graph that runs.  ``standard`` is reserved:
without ``[graphs.standard]`` the built-in graph is used; with it, that stored
graph replaces the built-in one.  ``enabled`` and ``standard_scenarios`` are
gone; only the schema migration still reads them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping

from . import limits as lim
from .errors import ConfigError
from .fields import float_, reject_unknown, string, table

_ID = re.compile(r"^[a-z0-9_-]+$")


@dataclass(frozen=True, slots=True)
class NodeConfig:
    """One node: ``params`` are its own settings, ``x``/``y`` only the editor's."""

    id: str
    type: str
    params: Mapping[str, Any] = field(default_factory=dict)
    x: float | None = None
    y: float | None = None


@dataclass(frozen=True, slots=True)
class GraphConfig:
    """``wires`` maps ``"node.input"`` to ``"node.output"`` (one wire per input)."""

    id: str
    title: str = ""
    nodes: Mapping[str, NodeConfig] = field(default_factory=dict)
    wires: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class GraphSettings:
    """``[graph]``: ``active`` names the one graph that runs (default ``standard``)."""

    active: str = lim.GRAPH_STANDARD_ID


def check_id(value: str, path: str) -> str:
    if not _ID.match(value) or len(value) > lim.GRAPH_ID_MAX_LENGTH:
        raise ConfigError(
            path,
            f"ungültige Kennung {value!r}: erlaubt sind a-z, 0-9, _ und - "
            f"(höchstens {lim.GRAPH_ID_MAX_LENGTH} Zeichen)",
        )
    return value


def parse_graph_settings(raw: Any) -> GraphSettings:
    data = table(raw, "graph")
    reject_unknown(data, {"active"}, "graph")
    if "active" not in data:
        return GraphSettings()
    value = string(data["active"], "graph.active")
    return GraphSettings(check_id(value, "graph.active"))


def _scalar(value: Any, path: str) -> Any:
    if isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return float_(value, path)
    if isinstance(value, list):
        return [_scalar(item, f"{path}[{index}]") for index, item in enumerate(value)]
    raise ConfigError(path, "muss ein Wert oder eine Liste von Werten sein")


def _parse_node(graph_id: str, node_id: str, raw: Any) -> NodeConfig:
    path = f"graphs.{graph_id}.nodes.{node_id}"
    check_id(node_id, path)
    data = table(raw, path)
    node_type = string(data.get("type"), f"{path}.type") if "type" in data else None
    if node_type is None:
        raise ConfigError(f"{path}.type", "fehlt")
    params: dict[str, Any] = {}
    position: dict[str, float] = {}
    for key, value in data.items():
        if key == "type":
            continue
        if key in ("x", "y"):
            position[key] = float_(value, f"{path}.{key}")
        else:
            params[key] = _scalar(value, f"{path}.{key}")
    return NodeConfig(node_id, node_type, params, position.get("x"), position.get("y"))


def _parse_wires(graph_id: str, raw: Any) -> dict[str, str]:
    path = f"graphs.{graph_id}.wires"
    wires: dict[str, str] = {}
    for target, source in table(raw, path).items():
        if isinstance(source, list):
            raise ConfigError(f"{path}.{target}", "ein Eingang darf höchstens eine Leitung haben")
        wires[target] = string(source, f"{path}.{target}")
    return wires


def check_graph_deletions(
    old: Mapping[str, Any],
    new: Mapping[str, Any],
    *,
    allow_remove_standard: bool = False,
) -> None:
    """Reject deleting the active graph or stored ``standard`` (except reset)."""

    old_graphs = old.get("graphs") if isinstance(old.get("graphs"), Mapping) else {}
    new_graphs = new.get("graphs") if isinstance(new.get("graphs"), Mapping) else {}
    if not isinstance(old_graphs, Mapping) or not isinstance(new_graphs, Mapping):
        return
    old_graph = old.get("graph") if isinstance(old.get("graph"), Mapping) else {}
    new_graph = new.get("graph") if isinstance(new.get("graph"), Mapping) else {}
    active = (
        new_graph.get("active", old_graph.get("active", lim.GRAPH_STANDARD_ID))
        if isinstance(new_graph, Mapping)
        else old_graph.get("active", lim.GRAPH_STANDARD_ID) if isinstance(old_graph, Mapping) else lim.GRAPH_STANDARD_ID
    )
    if (
        lim.GRAPH_STANDARD_ID in old_graphs
        and lim.GRAPH_STANDARD_ID not in new_graphs
        and not allow_remove_standard
    ):
        raise ConfigError(
            f"graphs.{lim.GRAPH_STANDARD_ID}",
            "der Graph standard kann nicht gelöscht werden; "
            "zum Zurücksetzen POST /api/graph/standard/reset verwenden",
        )
    if active != lim.GRAPH_STANDARD_ID and active in old_graphs and active not in new_graphs:
        raise ConfigError(
            f"graphs.{active}",
            f"der aktive Graph {active!r} kann nicht gelöscht werden; "
            "zuerst einen anderen Graphen aktivieren",
        )


def parse_graphs(raw: Any) -> dict[str, GraphConfig]:
    graphs: dict[str, GraphConfig] = {}
    for graph_id, item in table(raw, "graphs").items():
        path = f"graphs.{graph_id}"
        check_id(graph_id, path)
        data = table(item, path)
        reject_unknown(data, {"title", "nodes", "wires"}, path)
        nodes = {
            node_id: _parse_node(graph_id, node_id, node)
            for node_id, node in table(data.get("nodes", {}), f"{path}.nodes").items()
        }
        graphs[graph_id] = GraphConfig(
            graph_id,
            title=string(data["title"], f"{path}.title", allow_empty=True) if "title" in data else "",
            nodes=nodes,
            wires=_parse_wires(graph_id, data.get("wires", {})),
        )
    return graphs
