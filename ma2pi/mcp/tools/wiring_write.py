"""Wiring tools that check or change graphs: validate, save, enable, delete.

A draft is the graph in the shape ``wiring_get_graph`` returns it.  Saving turns
it into a merge patch below ``graphs.<id>`` (``graphpatch``): positions of known
nodes stay, ``enabled`` is never taken from the draft, and a new graph starts
switched off.  Every write goes through the shared path in ``ma2pi.mcp.writing``.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from ...config import ConfigError
from ...config.limits import GRAPH_STANDARD_ID
from ...web.serialize import serialize_graph
from ..boundary import new_commands
from ..context import ToolContext
from ..graphpatch import draft_patch
from ..protocol import Tool, ToolError
from ..writing import check_generation, check_write_allowed, commit, expected_generation_of
from .common import with_scenario

_GENERATION = {
    "type": "integer",
    "minimum": 0,
    "description": "Generation aus dem letzten Lesen; bei veraltetem Stand lehnt das Werkzeug ab.",
}
_GRAPH = {"type": "string", "description": "Kennung des Graphen (nicht standard)."}
_DRAFT = {
    "type": "object",
    "description": (
        "Der gewünschte Endzustand des Graphen: title, nodes (Kennung → Knoten mit type und "
        "Parametern, optional x/y) und wires (Ziel-Port → Quell-Port, z. B. "
        '"base.in": "key.pressed"). Fehlende Knoten und Leitungen werden gelöscht. '
        "enabled wird ignoriert."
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
    """``wiring_save_graph``, ``wiring_set_enabled`` and ``wiring_delete_graph``."""

    return [
        Tool(
            name="wiring_save_graph",
            title="Verdrahtung: Graph speichern",
            description=(
                "Speichert einen Graph-Entwurf (braucht mcp.write). Positionen vorhandener Knoten "
                "bleiben, enabled bleibt unverändert; ein neuer Graph wird ausgeschaltet angelegt "
                "und mit wiring_set_enabled eingeschaltet. Erst wiring_validate aufrufen und "
                "expected_generation aus wiring_overview übergeben. Der Graph standard ist nicht "
                "speicherbar."
            ),
            input_schema=_schema(
                {"graph": _GRAPH, "draft": _DRAFT, "expected_generation": _GENERATION},
                ["graph", "draft", "expected_generation"],
            ),
            handler=_save(ctx),
        ),
        Tool(
            name="wiring_set_enabled",
            title="Verdrahtung: Graph ein- oder ausschalten",
            description=(
                "Schaltet einen gespeicherten Graphen ein oder aus (braucht mcp.write). Ein "
                "eingeschalteter Graph wirkt sofort; consume = true nimmt seine Controls dem "
                "Mapping weg. Der Graph standard ist nicht schaltbar."
            ),
            input_schema=_schema(
                {
                    "graph": _GRAPH,
                    "enabled": {"type": "boolean"},
                    "expected_generation": _GENERATION,
                },
                ["graph", "enabled", "expected_generation"],
            ),
            handler=_set_enabled(ctx),
        ),
        Tool(
            name="wiring_delete_graph",
            title="Verdrahtung: Graph löschen",
            description=(
                "Löscht einen gespeicherten Graphen samt Knoten und Leitungen (braucht mcp.write). "
                "Es entsteht wie bei jedem Speichern ein Backup. Der Graph standard ist nicht "
                "löschbar."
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
            "Für eigene Anpassungen eine Kopie unter anderer Kennung speichern."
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


def _plan(ctx: ToolContext, arguments: Mapping[str, Any]) -> tuple[str, dict[str, Any] | None, dict[str, Any] | None]:
    """Graph id, stored graph (``None`` when new) and the patch for it (``None`` when unchanged)."""

    gid = _graph_id(arguments)
    draft = _draft(arguments)
    stored = _stored(ctx, gid)
    return gid, stored, draft_patch(stored, draft)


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
                "Neuer Graph: wird ausgeschaltet gespeichert; mit wiring_set_enabled einschalten."
            )
        if not ctx.config.mcp.write:
            notes.append("mcp.write ist aus: gespeichert wird erst nach dem Einschalten.")
        result: dict[str, Any] = with_scenario(
            ctx,
            {
                "valid": True,
                "graph": gid,
                "is_new": stored is None,
                "changed": patch is not None,
                "generation": ctx.generation,
                "summary": _summary(stored, patch),
                "notes": notes,
            },
        )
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
            return with_scenario(
                ctx,
                {
                    "saved": False,
                    "graph": gid,
                    "generation": ctx.generation,
                    "note": f"Graph {gid!r} ist unverändert: nichts gespeichert.",
                },
            )
        result = await commit(
            ctx,
            tool="wiring_save_graph",
            target=f"graphs.{gid}",
            patch={"graphs": {gid: patch}},
            expected_generation=generation,
        )
        created = stored is None
        saved = ctx.config.graphs.get(gid)
        response: dict[str, Any] = with_scenario(
            ctx,
            {
                "saved": True,
                "graph": gid,
                "created": created,
                "enabled": bool(saved.enabled) if saved is not None else False,
                "generation": result["generation"],
                "summary": _summary(stored, patch),
            },
        )
        if created:
            response["next_step"] = (
                f"Der Graph ist ausgeschaltet. Mit wiring_set_enabled (graph={gid!r}, "
                "enabled=true) einschalten, wenn er wirken soll."
            )
        return response

    return handle


def _set_enabled(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        check_write_allowed(ctx)
        generation = expected_generation_of(arguments)
        gid = _graph_id(arguments)
        enabled = arguments.get("enabled")
        if not isinstance(enabled, bool):
            raise ToolError("enabled: true oder false erwartet.")
        stored = _existing(ctx, gid)
        if bool(stored["enabled"]) == enabled:
            check_generation(ctx, generation)
            state = "eingeschaltet" if enabled else "ausgeschaltet"
            return with_scenario(
                ctx,
                {
                    "saved": False,
                    "graph": gid,
                    "enabled": enabled,
                    "generation": ctx.generation,
                    "note": f"Graph {gid!r} ist schon {state}: nichts geändert.",
                },
            )
        result = await commit(
            ctx,
            tool="wiring_set_enabled",
            target=f"graphs.{gid} enabled={str(enabled).lower()}",
            patch={"graphs": {gid: {"enabled": enabled}}},
            expected_generation=generation,
        )
        return with_scenario(
            ctx,
            {
                "saved": True,
                "graph": gid,
                "enabled": enabled,
                "generation": result["generation"],
            },
        )

    return handle


def _delete(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        check_write_allowed(ctx)
        generation = expected_generation_of(arguments)
        gid = _graph_id(arguments)
        _existing(ctx, gid)
        result = await commit(
            ctx,
            tool="wiring_delete_graph",
            target=f"graphs.{gid} gelöscht",
            patch={"graphs": {gid: None}},
            expected_generation=generation,
        )
        return with_scenario(
            ctx,
            {
                "saved": True,
                "graph": gid,
                "deleted": True,
                "generation": result["generation"],
            },
        )

    return handle
