"""``/api/graph``: node catalog, the standard graph, live values.

Only the daemon's own signal graph is read here; nothing writes through these
routes (graphs are saved with ``PUT /api/config`` like any other section).
"""

from __future__ import annotations

from aiohttp import web

from ...config import limits as lim
from ...graph.nodes import NODE_TYPES
from ...graph.standard import compile_standard, settings_for_nodes, standard_notes
from ...graph.types import SIGNALS
from ...graph.watch import GraphWatch
from ..deps import current_config, json_body, require
from ..errors import json_error
from ..keys import GRAPH_WATCH_KEY
from ..serialize import serialize_graph


def nodes_payload() -> dict:
    """The node catalog; also the source of the editor's test fixture."""

    return {
        "signals": list(SIGNALS),
        "types": [node.to_payload() for node in NODE_TYPES.values()],
        "limits": {
            "id_max_length": lim.GRAPH_ID_MAX_LENGTH,
            "standard_id": lim.GRAPH_STANDARD_ID,
            "step_factor": lim.GRAPH_STEP_FACTOR,
        },
    }


async def get_nodes(request: web.Request) -> web.Response:
    return web.json_response(nodes_payload())


def standard_payload(config) -> dict:
    """Same body as ``GET /api/graph/standard`` (read-only compiled graph)."""

    graph = compile_standard(config)
    return {
        "active": config.graph.standard_scenarios == "on",
        "graph": serialize_graph(graph),
        "notes": standard_notes(config),
        "settings": settings_for_nodes(graph.nodes),
    }


async def get_standard(request: web.Request) -> web.Response:
    return web.json_response(standard_payload(current_config(request.app)))


def _watch(request: web.Request) -> GraphWatch:
    return require(request, GRAPH_WATCH_KEY, "graph_unavailable", "Kein Graph-Laufzeitsystem aktiv")


async def post_watch(request: web.Request) -> web.Response:
    watch = _watch(request)
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    graph = body.get("graph")
    if not isinstance(graph, str):
        return json_error(422, "invalid_graph", "graph: Kennung des Graphen erwartet")
    if graph not in watch.runtime.graphs:
        return json_error(404, "unknown_graph", f"Graph {graph!r} ist nicht geladen")
    return web.json_response({"graph": graph, "expires_in": watch.lease(graph)})


async def get_state(request: web.Request) -> web.Response:
    watch = _watch(request)
    runtime = watch.runtime
    wanted = request.query.get("graph")
    if wanted is not None and wanted not in runtime.graphs:
        return json_error(404, "unknown_graph", f"Graph {wanted!r} ist nicht geladen")
    status = runtime.status()
    nodes = runtime.snapshot()
    ids = [wanted] if wanted is not None else sorted(runtime.graphs)
    return web.json_response(
        {
            "signals": status["signals"],
            "graphs": {
                gid: {
                    "active": runtime.graphs[gid].enabled and runtime.graphs[gid].fault is None,
                    "fault": runtime.graphs[gid].fault,
                    "nodes": nodes[gid],
                }
                for gid in ids
            },
        }
    )


def register(app: web.Application) -> None:
    app.router.add_get("/api/graph/nodes", get_nodes)
    app.router.add_get("/api/graph/standard", get_standard)
    app.router.add_post("/api/graph/watch", post_watch)
    app.router.add_get("/api/graph/state", get_state)
