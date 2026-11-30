"""Live observation of an active graph via a private ``GraphRuntime`` listener."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any

from ...config.limits import GRAPH_STANDARD_ID
from ...graph.evaluate import GraphRt, NodeRt
from ...graph.runtime import GraphRuntime
from ..context import ToolContext
from ..protocol import Tool, ToolError
from .common import with_scenario

_MAX_EVENTS = 200
_DEFAULT_SECONDS = 3
_SECONDS_MIN = 0
_SECONDS_MAX = 10

_sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
_now: Callable[[], float] = time.monotonic

_NO_ARGS: dict[str, Any] = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}


def wiring_observe_tools(
    ctx: ToolContext,
    *,
    sleep: Callable[[float], Awaitable[None]] | None = None,
    now: Callable[[], float] | None = None,
) -> list[Tool]:
    """One read-only tool that samples a live graph for a short window."""

    return [
        _tool(
            "wiring_observe",
            "Verdrahtung: Live beobachten",
            "Liefert den Live-Stand eines aktiven Graphen und sammelt optional "
            "für 0 bis 10 Sekunden (Standard 3) Impulse, Drehschritte und "
            "Wertänderungen. Fenster 0 gibt nur den aktuellen Stand der Ausgänge. "
            "Beobachtet über einen eigenen Listener; die Live-Ansicht des Editors "
            "bleibt unberührt. Ausgeschaltete Graphen und standard sind nicht "
            "beobachtbar. Aufrufen, um zu prüfen, ob Tasten und Encoder im Graphen "
            "ankommen.",
            _observe(ctx, sleep=sleep, now=now),
            {
                "type": "object",
                "properties": {
                    "graph": {
                        "type": "string",
                        "description": "Kennung eines gespeicherten, in der Laufzeit aktiven Graphen.",
                    },
                    "seconds": {
                        "type": "number",
                        "minimum": _SECONDS_MIN,
                        "maximum": _SECONDS_MAX,
                        "default": _DEFAULT_SECONDS,
                        "description": (
                            "Beobachtungsfenster in Sekunden (0 bis 10). 0 liefert nur den "
                            f"aktuellen Stand ohne zu warten. Standard {_DEFAULT_SECONDS}."
                        ),
                    },
                },
                "required": ["graph"],
                "additionalProperties": False,
            },
        )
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


def _observe(
    ctx: ToolContext,
    *,
    sleep: Callable[[float], Awaitable[None]] | None,
    now: Callable[[], float] | None,
) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        gid = _graph_id(arguments)
        seconds = _seconds(arguments)
        runtime, graph = _active_runtime_graph(ctx, gid)
        sleeper = sleep if sleep is not None else _sleep
        clock = now if now is not None else _now
        events: list[dict[str, Any]] = []
        truncated = False
        started = clock()

        def listener(node: NodeRt, port: str, value: Any) -> None:
            nonlocal truncated
            if node.graph_id != gid:
                return
            if len(events) >= _MAX_EVENTS:
                truncated = True
                return
            events.append(
                {
                    "node": node.id,
                    "port": port,
                    "value": value,
                    "t_ms": max(0, round((clock() - started) * 1000)),
                }
            )

        if seconds == 0:
            return _payload(ctx, gid, seconds, graph, runtime, events, truncated)

        runtime.add_change_listener(listener)
        try:
            await sleeper(float(seconds))
        finally:
            runtime.remove_change_listener(listener)
        return _payload(ctx, gid, seconds, graph, runtime, events, truncated)

    return handle


def _graph_id(arguments: dict[str, Any]) -> str:
    gid = arguments.get("graph")
    if not isinstance(gid, str) or not gid:
        raise ToolError("graph: Kennung des Graphen erwartet.")
    return gid


def _seconds(arguments: dict[str, Any]) -> int | float:
    if "seconds" not in arguments:
        return _DEFAULT_SECONDS
    value = arguments["seconds"]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ToolError("seconds: Zahl zwischen 0 und 10 erwartet.")
    if value < _SECONDS_MIN or value > _SECONDS_MAX:
        raise ToolError("seconds: Wert muss zwischen 0 und 10 liegen.")
    return value


def _active_runtime_graph(ctx: ToolContext, gid: str) -> tuple[GraphRuntime, GraphRt]:
    if gid == GRAPH_STANDARD_ID:
        if ctx.config.graph.standard_scenarios == "on":
            raise ToolError(
                "Der Standard-Graph läuft im Mapping und nur mit den Bank-Knoten als "
                "Graph, daher ist er nicht beobachtbar."
            )
        raise ToolError(
            "Der Standard-Graph ist ausgeschaltet (standard_scenarios = off) und "
            "liefert keine Signale."
        )
    stored = ctx.config.graphs.get(gid)
    watch = ctx.graph_watch
    runtime_graph = watch.runtime.graphs.get(gid) if watch is not None else None
    if stored is None and runtime_graph is None:
        raise ToolError(
            f"Graph {gid!r} ist unbekannt. wiring_overview listet die geladenen Graphen."
        )
    if stored is not None and not stored.enabled:
        raise ToolError(
            f"Graph {gid!r} ist ausgeschaltet (enabled = false): er liefert keine "
            "Signale. Mit wiring_set_enabled einschalten."
        )
    if watch is None:
        raise ToolError("Kein Graph-Laufzeitsystem aktiv.")
    runtime = watch.runtime
    graph = runtime_graph
    if graph is None:
        raise ToolError(
            f"Graph {gid!r} ist in der Laufzeit nicht aktiv: er liefert keine Signale."
        )
    if graph.fault is not None:
        raise ToolError(
            f"Graph {gid!r} ist fehlerhaft und liefert keine Signale: {graph.fault}"
        )
    if not graph.enabled:
        raise ToolError(
            f"Graph {gid!r} ist ausgeschaltet (enabled = false): er liefert keine "
            "Signale. Mit wiring_set_enabled einschalten."
        )
    return runtime, graph


def _payload(
    ctx: ToolContext,
    gid: str,
    seconds: int | float,
    graph: GraphRt,
    runtime: GraphRuntime,
    events: list[dict[str, Any]],
    truncated: bool,
) -> dict[str, Any]:
    return with_scenario(
        ctx,
        {
            "graph": gid,
            "window_seconds": seconds,
            "generation": ctx.generation,
            "state": {node.id: dict(node.out) for node in graph.order},
            "signals": dict(runtime.signals),
            "events": events,
            "truncated": truncated,
        },
    )
