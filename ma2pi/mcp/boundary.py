"""What an MCP write may touch, and which free grandMA2 command lines it would add."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..config import AppConfig
from ..config import limits as lim
from ..web.serialize import redacted_config

#: Control assignments below ``mapping``, global and per bank.
_MAPPING_KEYS = frozenset({"keys", "playbacks", "modifiers", "encoders", "screen_encoders", "device_banks"})
_LAYER_KEYS = frozenset({"keys", "playbacks", "encoders"})
#: OSC listener and MSC translation.  Command rows and ``allow_commands`` stay out.
_OSC_KEYS = frozenset({"enabled", "bind", "port", "msc"})
_MSC_KEYS = frozenset({"enabled", "host", "port", "mode", "protocols"})
COMMAND_NODE = "ma.command"


def violations(patch: Mapping[str, Any]) -> list[str]:
    """Paths of ``patch`` outside graphs and control assignments (empty: inside the boundary)."""

    found: list[str] = []
    for top, value in patch.items():
        if top == "graphs":
            _check_graphs(value, found)
        elif top == "mapping":
            _check_mapping(value, found)
        elif top == "graph":
            _check_graph_settings(value, found)
        elif top == "osc":
            _check_osc(value, found)
        else:
            found.append(top)
    return found


def _check_osc(value: Any, found: list[str]) -> None:
    if not isinstance(value, Mapping):
        found.append("osc")
        return
    for key, item in value.items():
        if key not in _OSC_KEYS:
            found.append(f"osc.{key}")
        elif key == "msc":
            if not isinstance(item, Mapping):
                found.append("osc.msc")
            else:
                found.extend(f"osc.msc.{name}" for name in item if name not in _MSC_KEYS)


def _check_graph_settings(value: Any, found: list[str]) -> None:
    if not isinstance(value, Mapping):
        found.append("graph")
        return
    for key in value:
        if key != "active":
            found.append(f"graph.{key}")


def _check_graphs(value: Any, found: list[str]) -> None:
    if not isinstance(value, Mapping):
        found.append("graphs")
        return
    for graph_id in value:
        if graph_id == lim.GRAPH_STANDARD_ID:
            found.append(f"graphs.{graph_id}")


def _check_mapping(value: Any, found: list[str]) -> None:
    if not isinstance(value, Mapping):
        found.append("mapping")
        return
    for key, item in value.items():
        if key not in _MAPPING_KEYS:
            found.append(f"mapping.{key}")
        elif key == "device_banks":
            _check_device_banks(item, found)


def _check_device_banks(value: Any, found: list[str]) -> None:
    if not isinstance(value, Mapping):
        found.append("mapping.device_banks")
        return
    for device, table in value.items():
        path = f"mapping.device_banks.{device}"
        if not isinstance(table, Mapping):
            found.append(path)
            continue
        for bank, layer in table.items():
            if not str(bank).isdigit():
                found.append(f"{path}.{bank}")
            elif not isinstance(layer, Mapping):
                found.append(f"{path}.{bank}")
            else:
                found.extend(f"{path}.{bank}.{key}" for key in layer if key not in _LAYER_KEYS)


def commands_of(config: AppConfig) -> dict[str, str]:
    """Every free command line the configuration would send, by location."""

    data = redacted_config(config)
    found: dict[str, str] = {}
    mapping = data.get("mapping", {})
    _collect_keys(mapping.get("keys", {}), "mapping.keys", found)
    for device, table in mapping.get("device_banks", {}).items():
        for bank, layer in table.items():
            if isinstance(layer, Mapping):
                _collect_keys(layer.get("keys", {}), f"mapping.device_banks.{device}.{bank}.keys", found)
    for graph_id, graph in data.get("graphs", {}).items():
        for node_id, node in graph.get("nodes", {}).items():
            if node.get("type") == COMMAND_NODE:
                found[f"graphs.{graph_id}.nodes.{node_id}"] = str(node.get("text", ""))
    return found


def _collect_keys(keys: Mapping[str, Any], prefix: str, found: dict[str, str]) -> None:
    for control, entry in keys.items():
        if isinstance(entry, Mapping) and entry.get("command") is not None:
            found[f"{prefix}.{control}"] = str(entry["command"])


def new_commands(before: AppConfig, after: AppConfig) -> dict[str, str]:
    """Command lines of ``after`` that are new or changed against ``before``."""

    old = commands_of(before)
    return {where: text for where, text in commands_of(after).items() if old.get(where) != text}
