"""Scenario tools: list (always) and activate (mcp.write, journaled)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from ...config_store.scenarios import scenario_state
from ..context import ToolContext
from ..protocol import Tool, ToolError
from ..writing import commit, expected_generation_of


def scenario_tools(ctx: ToolContext) -> list[Tool]:
    """``scenario_list`` (read) and ``scenario_activate`` (write)."""

    return [
        Tool(
            name="scenario_list",
            title="Szenarien: Liste",
            description=(
                "Liefert die Szenarien mit Kennung und Titel, welches aktiv ist, ob die "
                "Konfiguration in Szenarien aufgeteilt ist, und die Generation. Immer "
                "erlaubt. Aufrufen, bevor ein Szenario aktiviert wird."
            ),
            input_schema={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            handler=_list(ctx),
            read_only=True,
        ),
        Tool(
            name="scenario_activate",
            title="Szenario aktivieren",
            description=(
                "Aktiviert ein vorhandenes Szenario (braucht mcp.write). Die bisherige "
                "Belegung und Verdrahtung werden vollständig ersetzt. expected_generation "
                "aus scenario_list oder ma2pi_status übergeben. Anlegen, Umbenennen und "
                "Löschen sind über MCP nicht möglich."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "scenario": {
                        "type": "string",
                        "description": "Kennung des Szenarios, das aktiv werden soll.",
                    },
                    "expected_generation": {
                        "type": "integer",
                        "minimum": 0,
                        "description": (
                            "Generation aus dem letzten Lesen; bei veraltetem Stand "
                            "lehnt das Werkzeug ab."
                        ),
                    },
                },
                "required": ["scenario", "expected_generation"],
                "additionalProperties": False,
            },
            handler=_activate(ctx),
        ),
    ]


def _list(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(_arguments: dict[str, Any]) -> dict[str, Any]:
        return scenario_state(ctx.config, ctx.generation)

    return handle


def _activate(
    ctx: ToolContext,
) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        scenario = arguments.get("scenario")
        if not isinstance(scenario, str) or not scenario.strip():
            raise ToolError("scenario: Kennung des Szenarios angeben.")
        known = {item.id: item.title for item in ctx.config.scenarios}
        if ctx.config.scenarios_dir is None and scenario != ctx.config.scenario.active:
            raise ToolError(
                "Die Konfiguration ist nicht in Szenarien aufgeteilt; "
                "nur das Szenario standard ist vorhanden. "
                "Ein anderes Szenario lässt sich so nicht aktivieren."
            )
        if scenario not in known:
            names = ", ".join(known) or "keine"
            raise ToolError(f"Szenario {scenario!r} gibt es nicht. Bekannt: {names}.")
        generation = expected_generation_of(arguments)
        result = await commit(
            ctx,
            tool="scenario_activate",
            target=scenario,
            patch={"scenario": {"active": scenario}},
            expected_generation=generation,
            skip_boundary=True,
        )
        return {
            "saved": True,
            "scenario": scenario,
            "generation": result["generation"],
            "active": ctx.config.scenario.active,
        }

    return handle
