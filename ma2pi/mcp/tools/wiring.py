"""Read-only wiring tools: overview, node catalog, examples and graph read."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from importlib.resources import files
from typing import Any

from ...config.errors import ConfigError
from ...config.limits import GRAPH_STANDARD_ID
from ...graph.standard import BANKS_ID, compile_standard
from ...graph.validate import compile_graph
from ...web.routes.graph import nodes_payload, standard_payload
from ...web.serialize import serialize_graph
from ..context import ToolContext
from ..protocol import Tool, ToolError

_NO_ARGS: dict[str, Any] = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}
_OVERVIEW_RULES = [
    "Graphen sind Signalnetze: Leitungen verbinden Knoten.port mit Knoten.port.",
    "Signaltypen müssen passen (bool, pulse, delta, number); Pflichteingänge müssen verdrahtet sein.",
    "Der Graph standard ist eingebaut und über MCP nicht speicherbar. Eine Änderung daran ist eine Kopie unter neuer Kennung. Die Kopie bleibt inaktiv, bis der Benutzer dem Aktivieren zugestimmt hat.",
    "consume = true nimmt ein Control dem Mapping weg, sobald der Graph aktiv ist.",
    "Genau ein Graph ist aktiv (graph.active). Speichern über MCP ändert den aktiven Graphen nicht.",
    "Aktivieren mit wiring_activate. Schreiben braucht mcp.write und die aktuelle expected_generation.",
]


def wiring_read_tools(ctx: ToolContext) -> list[Tool]:
    """Overview, node catalog, editor examples and stored/standard graphs."""

    return [
        _tool(
            "wiring_overview",
            "Verdrahtung: Überblick",
            "Kurzer Überblick über die Verdrahtung: Regeln in Kurzform, alle Graphen "
            "mit Kennung, Titel, active und fault, die Kennung des aktiven Graphen "
            "und die Konfigurationsgeneration. Zuerst aufrufen, "
            "wenn ein Graph gelesen, geprüft oder geändert werden soll.",
            _overview(ctx),
        ),
        _tool(
            "wiring_node_types",
            "Verdrahtung: Knotentypen",
            "Knotenkatalog der Verdrahtung, derselbe wie GET /api/graph/nodes. Ohne "
            "Argument eine Kurzliste (id, category, kind, label, help). Mit types die "
            "vollen Parameter und Anschlussregeln der genannten Typen. Aufrufen, bevor "
            "Knoten angelegt oder Leitungen gezogen werden.",
            _node_types(),
            {
                "type": "object",
                "properties": {
                    "types": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": (
                            "Knotentypen, deren volle Beschreibung geliefert werden soll. "
                            "Ohne dieses Argument nur die Kurzliste."
                        ),
                    }
                },
                "additionalProperties": False,
            },
        ),
        _tool(
            "wiring_examples",
            "Verdrahtung: Beispiele",
            "Editor-Vorlagen als fertige Graphen inkl. der Controls und Geräte, die "
            "jede Vorlage voraussetzt. Enthält unter anderem „Zweitbelegung per "
            "Ebenen-Taste“. Aufrufen, um einen gültigen Ausgangspunkt für einen neuen "
            "Graphen zu bekommen; Controls müssen auf die echten Geräte angepasst werden.",
            _examples(),
        ),
        _tool(
            "wiring_get_graph",
            "Verdrahtung: Graph lesen",
            "Liest einen gespeicherten Graphen oder den Standard-Graphen "
            '(graph="standard") mit aufgelösten Ports je Knoten, ob er aktiv ist '
            "und der aktuellen Generation. standard ist schreibgeschützt und identisch "
            "mit GET /api/graph/standard. Unbekannte Kennungen werden abgelehnt. "
            "Aufrufen, bevor ein Graph geändert oder mit einem Entwurf verglichen wird.",
            _get_graph(ctx),
            {
                "type": "object",
                "properties": {
                    "graph": {
                        "type": "string",
                        "description": (
                            'Kennung des Graphen, oder "standard" für den Standard-Graphen.'
                        ),
                    }
                },
                "required": ["graph"],
                "additionalProperties": False,
            },
        ),
    ]


def _tool(
    name: str,
    title: str,
    description: str,
    handler: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]],
    schema: dict[str, Any] | None = None,
) -> Tool:
    return Tool(
        name=name,
        title=title,
        description=description,
        input_schema=schema if schema is not None else _NO_ARGS,
        handler=handler,
        read_only=True,
    )


def _overview(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(_arguments: dict[str, Any]) -> dict[str, Any]:
        return {
            "rules": list(_OVERVIEW_RULES),
            "graphs": _graph_entries(ctx),
            "active": ctx.config.graph.active,
            "generation": ctx.generation,
        }

    return handle


def _graph_entries(ctx: ToolContext) -> list[dict[str, Any]]:
    live = _runtime_graphs(ctx)
    active_id = ctx.config.graph.active
    entries: list[dict[str, Any]] = [
        {
            "id": GRAPH_STANDARD_ID,
            "title": "Standard",
            "active": active_id == GRAPH_STANDARD_ID,
            "fault": (live.get(GRAPH_STANDARD_ID) or {}).get("fault"),
            "read_only": GRAPH_STANDARD_ID not in ctx.config.graphs,
        }
    ]
    seen: set[str] = {GRAPH_STANDARD_ID}
    for gid, graph in ctx.config.graphs.items():
        if gid == GRAPH_STANDARD_ID:
            continue
        seen.add(gid)
        status = live.get(gid)
        entries.append(
            {
                "id": gid,
                "title": graph.title,
                "active": gid == active_id,
                "fault": status["fault"] if status else None,
            }
        )
    for gid, status in live.items():
        if gid not in seen and gid != BANKS_ID:  # Teil der Standard-Logik, kein eigener Graph
            entries.append({**status, "active": gid == active_id})
    return entries


def _runtime_graphs(ctx: ToolContext) -> dict[str, dict[str, Any]]:
    watch = ctx.graph_watch
    if watch is None:
        return {}
    runtime = watch.runtime
    status = runtime.status()["graphs"]
    return {
        gid: {
            "id": gid,
            "title": graph.title,
            "active": gid == ctx.config.graph.active,
            "fault": status[gid]["fault"] if gid in status else graph.fault,
        }
        for gid, graph in runtime.graphs.items()
        if not graph.shadow
    }


def _node_types() -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        catalog = nodes_payload()
        wanted = arguments.get("types")
        if wanted is None:
            return {
                "types": [
                    {
                        "id": item["id"],
                        "category": item["category"],
                        "kind": item["kind"],
                        "label": item["label"],
                        "help": item["help"],
                    }
                    for item in catalog["types"]
                ]
            }
        if not isinstance(wanted, list) or any(not isinstance(name, str) for name in wanted):
            raise ToolError("types muss eine Liste von Knotentyp-Kennungen sein.")
        by_id = {item["id"]: item for item in catalog["types"]}
        selected = []
        for name in wanted:
            item = by_id.get(name)
            if item is None:
                raise ToolError(f"Unbekannter Knotentyp {name!r}.")
            selected.append(item)
        return {**catalog, "types": selected}

    return handle


def _examples() -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(_arguments: dict[str, Any]) -> dict[str, Any]:
        return {"examples": [_example_entry(eid, template) for eid, template in _load_examples().items()]}

    return handle


def _load_examples() -> dict[str, Any]:
    text = files("ma2pi.mcp").joinpath("examples.json").read_text(encoding="utf-8")
    return json.loads(text)


def _example_entry(example_id: str, template: dict[str, Any]) -> dict[str, Any]:
    graph = template["graph"]
    controls: list[str] = []
    devices: list[str] = []
    for node in graph.get("nodes", {}).values():
        control = node.get("control")
        if isinstance(control, str) and control not in controls:
            controls.append(control)
        device = node.get("device")
        if isinstance(device, str) and device and device not in devices:
            devices.append(device)
    return {
        "id": example_id,
        "title": graph.get("title", ""),
        "requires": list(template.get("requires") or []),
        "controls": controls,
        "devices": devices,
        "graph": graph,
    }


def _get_graph(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        gid = arguments.get("graph")
        if not isinstance(gid, str) or not gid:
            raise ToolError("graph: Kennung des Graphen erwartet.")
        config = ctx.config
        if gid == GRAPH_STANDARD_ID:
            payload = standard_payload(config)
            compiled = compile_graph(config, compile_standard(config), "graph.standard")
            return {
                **payload,
                "id": GRAPH_STANDARD_ID,
                "read_only": True,
                "generation": ctx.generation,
                "ports": _resolved_ports(compiled),
            }
        stored = config.graphs.get(gid)
        if stored is None:
            raise ToolError(f"Graph {gid!r} ist nicht geladen.")
        try:
            compiled = compile_graph(config, stored, f"graphs.{gid}")
        except ConfigError as exc:
            raise ToolError(str(exc)) from exc
        return {
            "id": gid,
            "active": gid == config.graph.active,
            "generation": ctx.generation,
            "graph": serialize_graph(stored),
            "ports": _resolved_ports(compiled),
        }

    return handle


def _resolved_ports(compiled) -> dict[str, list[dict[str, Any]]]:
    return {
        nid: [port.to_payload() for port in node.ports.values()]
        for nid, node in compiled.nodes.items()
    }
