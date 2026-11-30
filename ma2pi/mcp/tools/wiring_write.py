"""Wiring tools that check or change graphs: validate, save, activate, delete.

A draft is the graph in the shape ``wiring_get_graph`` returns it.  Saving turns
it into a merge patch below ``graphs.<id>`` (``graphpatch``).  The server sets
``x`` and ``y`` on every node the way the editor's Anordnen button does
(columns by wire depth, grid 20); a ``y`` already in the draft only orders the
first column.  ``enabled`` in a draft is ignored, and a new graph starts
inactive.  Every write goes through the shared path in ``ma2pi.mcp.writing``.
"""

from __future__ import annotations

import copy
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from ...config import ConfigError
from ...config.limits import GRAPH_STANDARD_ID
from ...graph.arrange import arrange
from ...graph.nodes import node_type
from ...graph.params import resolve_params
from ...web.keys import PRESENCE_KEY
from ...web.presence import Touch
from ...web.serialize import serialize_graph
from ..boundary import new_commands
from ..context import ToolContext
from ..graphpatch import _positions_kept, draft_patch
from ..protocol import Tool, ToolError
from ..writing import (
    check_generation,
    check_write_allowed,
    commit,
    expected_generation_of,
)

_GENERATION = {
    "type": "integer",
    "minimum": 0,
    "description": "Generation aus dem letzten Lesen; bei veraltetem Stand lehnt das Werkzeug ab.",
}
_GRAPH = {"type": "string", "description": "Kennung des Graphen (nicht standard)."}
_ACTIVATE_GRAPH = {
    "type": "string",
    "description": 'Kennung des Graphen, oder "standard" für den Standard-Graphen.',
}
_DRAFT = {
    "type": "object",
    "description": (
        "Der gewünschte Endzustand des Graphen: title, nodes (Kennung → Knoten mit type und "
        "Parametern, optional x/y) und wires (Ziel-Port → Quell-Port, z. B. "
        '"base.in": "key.pressed"). Fehlende Knoten und Leitungen werden gelöscht. '
        "Beim Speichern setzt der Server x und y neu, wie die Schaltfläche Anordnen: "
        "Spalten nach der Tiefe der Leitungen, Knoten an ihren Quellen, Raster 20. "
        "Ein y im Entwurf ordnet nur die erste Spalte. "
        "enabled im Entwurf wird ignoriert."
    ),
}


def wiring_validate_tools(ctx: ToolContext) -> list[Tool]:
    """``wiring_validate``: check a draft without writing."""

    return [
        Tool(
            name="wiring_validate",
            title="Verdrahtung: Entwurf prüfen",
            description=(
                "Prüft einen Graph-Entwurf mit derselben Validierung wie beim Speichern, ohne zu "
                "schreiben (auch bei mcp.write = false). Fehler nennen den Feldpfad, etwa "
                "graphs.<id>.wires.<ziel>. Die Antwort zeigt, was sich gegenüber dem gespeicherten "
                "Stand ändern würde. Ein neuer oder geänderter ma.command-Knoten wird als gültig "
                "gemeldet; Speichern braucht dann mcp.allow_commands."
            ),
            input_schema=_schema({"graph": _GRAPH, "draft": _DRAFT}, ["graph", "draft"]),
            handler=_validate(ctx),
            read_only=True,
        )
    ]


def wiring_write_tools(ctx: ToolContext) -> list[Tool]:
    """``wiring_save_graph``, ``wiring_activate`` and ``wiring_delete_graph``."""

    return [
        Tool(
            name="wiring_save_graph",
            title="Verdrahtung: Graph speichern",
            description=(
                "Speichert einen Graph-Entwurf (braucht mcp.write). Der Server setzt x und y "
                "neu, wie die Schaltfläche Anordnen: Spalten nach der Tiefe der Leitungen, "
                "Raster 20. Ein y im Entwurf ordnet nur die erste Spalte. "
                "Ein neuer Graph wird inaktiv angelegt. Den Standard nicht überschreiben: "
                "den Entwurf als Kopie unter neuer Kennung speichern. wiring_activate erst aufrufen, "
                "nachdem der Benutzer gefragt wurde und zugestimmt hat. "
                "Erst wiring_validate aufrufen und expected_generation aus wiring_overview übergeben."
            ),
            input_schema=_schema(
                {"graph": _GRAPH, "draft": _DRAFT, "expected_generation": _GENERATION},
                ["graph", "draft", "expected_generation"],
            ),
            handler=_save(ctx),
        ),
        Tool(
            name="wiring_activate",
            title="Verdrahtung: Graph aktivieren",
            description=(
                "Macht einen gespeicherten Graphen oder den Standard-Graphen zum einzigen aktiven "
                "Graphen (braucht mcp.write). Vor dem Aufruf den Benutzer fragen, ob dieser Graph "
                "aktiv werden soll, und nur bei Zustimmung aufrufen. Der bisherige Graph gibt "
                "gehaltene Ausgänge frei; ein Graph lässt sich nicht ausschalten, nur ein anderer aktivieren."
            ),
            input_schema=_schema(
                {
                    "graph": _ACTIVATE_GRAPH,
                    "expected_generation": _GENERATION,
                },
                ["graph", "expected_generation"],
            ),
            handler=_activate(ctx),
        ),
        Tool(
            name="wiring_delete_graph",
            title="Verdrahtung: Graph löschen",
            description=(
                "Löscht einen gespeicherten Graphen samt Knoten und Leitungen (braucht mcp.write). "
                "Es entsteht wie bei jedem Speichern ein Backup. Der aktive Graph und der Graph "
                "standard sind nicht löschbar."
            ),
            input_schema=_schema(
                {"graph": _GRAPH, "expected_generation": _GENERATION},
                ["graph", "expected_generation"],
            ),
            handler=_delete(ctx),
        ),
    ]


def _schema(properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


# ---------------------------------------------------------------------------
# Arguments


def _graph_id(arguments: Mapping[str, Any]) -> str:
    gid = arguments.get("graph")
    if not isinstance(gid, str) or not gid.strip():
        raise ToolError("graph: Kennung des Graphen erwartet.")
    if gid == GRAPH_STANDARD_ID:
        raise ToolError(
            "graph: Der Graph standard ist eingebaut und nicht änderbar. "
            "Den Entwurf als Kopie unter einer anderen Kennung speichern und erst nach "
            "Zustimmung des Benutzers aktivieren."
        )
    return gid


def _stored(ctx: ToolContext, gid: str) -> dict[str, Any] | None:
    graph = ctx.config.graphs.get(gid)
    return serialize_graph(graph) if graph is not None else None


def _existing(ctx: ToolContext, gid: str) -> dict[str, Any]:
    stored = _stored(ctx, gid)
    if stored is None:
        known = ", ".join(ctx.config.graphs) or "keine"
        raise ToolError(f"graph: Graph {gid!r} ist nicht gespeichert. Gespeichert: {known}.")
    return stored


def _activate_id(ctx: ToolContext, arguments: Mapping[str, Any]) -> str:
    gid = arguments.get("graph")
    if not isinstance(gid, str) or not gid.strip():
        raise ToolError("graph: Kennung des Graphen erwartet.")
    if gid != GRAPH_STANDARD_ID:
        _existing(ctx, gid)
    return gid


def _draft(arguments: Mapping[str, Any]) -> dict[str, Any]:
    draft = arguments.get("draft")
    if not isinstance(draft, dict):
        raise ToolError("draft: Der Graph als Objekt mit title, nodes und wires erwartet.")
    for key in ("nodes", "wires"):
        if key in draft and not isinstance(draft[key], dict):
            raise ToolError(f"draft.{key}: muss ein Objekt sein.")
    return draft


def _failure(exc: ConfigError | ValueError) -> ToolError:
    if isinstance(exc, ConfigError) and exc.path:
        return ToolError(f"Ungültig: {exc.path}: {exc.detail}")
    return ToolError(f"Ungültig: {exc}")


# ---------------------------------------------------------------------------
# Plan


def _check_draft_params(gid: str, draft: Mapping[str, Any]) -> None:
    """Reject parameter values before ``arrange`` expands ports from them."""

    nodes = draft.get("nodes")
    if not isinstance(nodes, dict):
        return
    for node_id, node in nodes.items():
        if not isinstance(node_id, str) or not isinstance(node, dict):
            continue
        kind = node_type(str(node.get("type") or ""))
        if kind is None:
            continue
        raw = {key: value for key, value in node.items() if key not in {"type", "x", "y"}}
        resolve_params(kind.params, raw, f"graphs.{gid}.nodes.{node_id}")


def _layout(stored: Mapping[str, Any] | None, draft: Mapping[str, Any]) -> dict[str, Any]:
    """Draft whose every node sits where the editor's Anordnen would put it.

    A ``y`` the draft omits is filled from the stored node first, so the first
    column keeps that vertical order.  ``arrange`` then sets ``x`` and ``y`` on
    every node.  The caller's draft is not changed.
    """

    prepared: dict[str, Any] = copy.deepcopy(dict(draft))
    if stored is not None:
        _positions_kept(stored, prepared)
    nodes = prepared.get("nodes")
    if not isinstance(nodes, dict):
        return prepared
    wires = prepared.get("wires")
    usable = {node_id: node for node_id, node in nodes.items() if isinstance(node, dict)}
    positions = arrange(usable, wires if isinstance(wires, dict) else {})
    for node_id, node in usable.items():
        node["x"], node["y"] = positions[node_id]
    return prepared


def _plan(ctx: ToolContext, arguments: Mapping[str, Any]) -> tuple[str, dict[str, Any] | None, dict[str, Any] | None]:
    """Graph id, stored graph (``None`` when new) and the patch for it (``None`` when unchanged)."""

    gid = _graph_id(arguments)
    stored = _stored(ctx, gid)
    draft = _draft(arguments)
    try:
        _check_draft_params(gid, draft)
    except (ConfigError, ValueError) as exc:
        raise _failure(exc) from exc
    return gid, stored, draft_patch(stored, _layout(stored, draft))


def _pieces(summary: Mapping[str, Any], *keys: str, kind: str) -> list[Touch]:
    return [Touch(kind, str(item)) for key in keys for item in summary.get(key, [])]


def _written_of(summary: Mapping[str, Any]) -> tuple[Touch, ...]:
    """Every node and wire a patch changed, in summary order."""

    return tuple(
        _pieces(summary, "nodes_added", "nodes_changed", "nodes_removed", kind="node")
        + _pieces(summary, "wires_set", "wires_removed", kind="wire")
    )


def _touch_of(summary: Mapping[str, Any]) -> Touch | None:
    """The last node a patch changed, or the last wire when no node changed."""

    nodes = _pieces(summary, "nodes_added", "nodes_changed", "nodes_removed", kind="node")
    if nodes:
        return nodes[-1]
    wires = _pieces(summary, "wires_set", "wires_removed", kind="wire")
    return wires[-1] if wires else None


def _announce(ctx: ToolContext, tool: str, graph: str, summary: Mapping[str, Any] | None) -> None:
    presence = ctx.app.get(PRESENCE_KEY)
    if presence is None:
        return
    recorded = summary or {}
    presence.announce_mcp(tool, graph, _touch_of(recorded), _written_of(recorded))
    presence.publish(ctx.bus)


def _summary(stored: Mapping[str, Any] | None, patch: Mapping[str, Any] | None) -> dict[str, Any]:
    """What a patch changes, in words an agent can check against its intent."""

    summary: dict[str, Any] = {
        "nodes_added": [],
        "nodes_removed": [],
        "nodes_changed": [],
        "wires_set": [],
        "wires_removed": [],
        "title_changed": False,
    }
    if patch is None:
        return summary
    before_nodes = (stored or {}).get("nodes") or {}
    for node_id, change in (patch.get("nodes") or {}).items():
        if change is None:
            summary["nodes_removed"].append(node_id)
        elif node_id not in before_nodes:
            summary["nodes_added"].append(node_id)
        else:
            summary["nodes_changed"].append(node_id)
    for target, source in (patch.get("wires") or {}).items():
        summary["wires_removed" if source is None else "wires_set"].append(target)
    summary["title_changed"] = "title" in patch
    return summary


def _validate(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        gid, stored, patch = _plan(ctx, arguments)
        notes: list[str] = []
        if stored is None:
            notes.append(
                "Neuer Graph: wird inaktiv gespeichert; mit wiring_activate aktivieren."
            )
        if not ctx.config.mcp.write:
            notes.append("mcp.write ist aus: gespeichert wird erst, wenn der Schalter an ist.")
        result: dict[str, Any] = {
            "valid": True,
            "graph": gid,
            "is_new": stored is None,
            "changed": patch is not None,
            "generation": ctx.generation,
            "summary": _summary(stored, patch),
            "notes": notes,
        }
        if patch is None:
            return result
        full = {"graphs": {gid: patch}}
        try:
            candidate = ctx.store.validate(full)
        except (ConfigError, ValueError) as exc:
            raise _failure(exc) from exc
        added = new_commands(ctx.config, candidate)
        if added and not ctx.config.mcp.allow_commands:
            where = ", ".join(sorted(added))
            notes.append(
                f"Gültig. Speichern braucht mcp.allow_commands, denn neue oder geänderte "
                f"freie MA-Befehle ({where}) würden gesendet."
            )
        result["patch"] = full
        return result

    return handle


def _save(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        check_write_allowed(ctx)
        generation = expected_generation_of(arguments)
        gid, stored, patch = _plan(ctx, arguments)
        if patch is None:
            check_generation(ctx, generation)
            return {
                "saved": False,
                "graph": gid,
                "generation": ctx.generation,
                "note": f"Graph {gid!r} ist unverändert: nichts gespeichert.",
            }
        result = await commit(
            ctx,
            tool="wiring_save_graph",
            target=f"graphs.{gid}",
            patch={"graphs": {gid: patch}},
            expected_generation=generation,
        )
        created = stored is None
        response: dict[str, Any] = {
            "saved": True,
            "graph": gid,
            "created": created,
            "active": ctx.config.graph.active == gid,
            "generation": result["generation"],
            "summary": _summary(stored, patch),
        }
        if created:
            response["next_step"] = (
                f"Der Graph ist inaktiv. Den Benutzer fragen, ob er aktiv werden soll. "
                f"Nur bei Zustimmung wiring_activate (graph={gid!r}) aufrufen."
            )
        _announce(ctx, "wiring_save_graph", gid, response["summary"])
        return response

    return handle


def _activate(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        check_write_allowed(ctx)
        generation = expected_generation_of(arguments)
        gid = _activate_id(ctx, arguments)
        if ctx.config.graph.active == gid:
            check_generation(ctx, generation)
            return {
                "saved": False,
                "graph": gid,
                "generation": ctx.generation,
                "note": f"Graph {gid!r} ist schon aktiv: nichts geändert.",
            }
        result = await commit(
            ctx,
            tool="wiring_activate",
            target=f"graph.active={gid}",
            patch={"graph": {"active": gid}},
            expected_generation=generation,
        )
        _announce(ctx, "wiring_activate", gid, None)
        return {
            "saved": True,
            "graph": gid,
            "generation": result["generation"],
        }

    return handle


def _delete(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        check_write_allowed(ctx)
        generation = expected_generation_of(arguments)
        gid = _graph_id(arguments)
        _existing(ctx, gid)
        if gid == ctx.config.graph.active:
            raise ToolError(
                f"Der aktive Graph {gid!r} kann nicht gelöscht werden. "
                "Zuerst einen anderen Graphen mit wiring_activate aktivieren."
            )
        result = await commit(
            ctx,
            tool="wiring_delete_graph",
            target=f"graphs.{gid} gelöscht",
            patch={"graphs": {gid: None}},
            expected_generation=generation,
        )
        _announce(ctx, "wiring_delete_graph", gid, None)
        return {"saved": True, "graph": gid, "deleted": True, "generation": result["generation"]}

    return handle
