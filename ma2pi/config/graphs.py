"""``[graph]`` and ``[graphs.<id>]``: the signal graphs (ADR-0031).

This module only reads the *shape*: ids, node tables and wires.  Whether a
node type exists, its parameters are in range and the wires fit together is
decided by ``ma2pi.graph.validate`` (called from the cross checks), because
that needs the node registry.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping

from . import limits as lim
from .errors import ConfigError
from .fields import bool_, choice, float_, reject_unknown, string, table

_ID = re.compile(r"^[a-z0-9_-]+$")
STANDARD_SCENARIOS = ("on", "off")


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
    enabled: bool = True
    nodes: Mapping[str, NodeConfig] = field(default_factory=dict)
    wires: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class GraphSettings:
    """``[graph]``: ``standard_scenarios = "off"`` hands the standard wiring to the user."""

    standard_scenarios: str = "on"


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
    reject_unknown(data, {"standard_scenarios"}, "graph")
    value = data.get("standard_scenarios", "on")
    return GraphSettings(choice(value, "graph.standard_scenarios", set(STANDARD_SCENARIOS)))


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


def parse_graphs(raw: Any) -> dict[str, GraphConfig]:
    graphs: dict[str, GraphConfig] = {}
    for graph_id, item in table(raw, "graphs").items():
        path = f"graphs.{graph_id}"
        check_id(graph_id, path)
        if graph_id == lim.GRAPH_STANDARD_ID:
            raise ConfigError(path, f"die Kennung {graph_id!r} ist für den Standard-Graphen reserviert")
        data = table(item, path)
        reject_unknown(data, {"title", "enabled", "nodes", "wires"}, path)
        nodes = {
            node_id: _parse_node(graph_id, node_id, node)
            for node_id, node in table(data.get("nodes", {}), f"{path}.nodes").items()
        }
        graphs[graph_id] = GraphConfig(
            graph_id,
            title=string(data["title"], f"{path}.title", allow_empty=True) if "title" in data else "",
            enabled=bool_(data["enabled"], f"{path}.enabled") if "enabled" in data else True,
            nodes=nodes,
            wires=_parse_wires(graph_id, data.get("wires", {})),
        )
    return graphs
