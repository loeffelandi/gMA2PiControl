"""``/api/graph``: node catalog, the standard graph, live values, reset.

Graphs are saved with ``PUT /api/config`` like any other section.  Resetting
the stored standard graph is the exception: ``POST /api/graph/standard/reset``.
"""

from __future__ import annotations

from aiohttp import web

from ...config import limits as lim
from ...graph.nodes import NODE_TYPES
from ...graph.standard import compile_standard, settings_for_nodes, standard_notes
from ...graph.types import SIGNALS
from ...i18n import language_of, localize, localize_detail, request_language
from ...graph.watch import GraphWatch
from ...runtime import ApplyBusy, StaleConfig
from ..deps import current_config, json_body, require, require_store
from ..errors import apply_error, json_error
from ..keys import BUS_KEY, GRAPH_WATCH_KEY
from ..serialize import redacted_config, serialize_graph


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
    return web.json_response(localize(nodes_payload(), language_of(request.headers)))


def standard_payload(config) -> dict:
    """Same body as ``GET /api/graph/standard`` (read-only compiled graph)."""

    graph = compile_standard(config)
    return {
        "active": config.graph.active == lim.GRAPH_STANDARD_ID,
        "graph": serialize_graph(graph),
        "notes": standard_notes(config),
        "settings": settings_for_nodes(graph.nodes),
    }


async def get_standard(request: web.Request) -> web.Response:
    return web.json_response(standard_payload(current_config(request.app)))


def _watch(request: web.Request) -> GraphWatch:
    return require(request, GRAPH_WATCH_KEY, "graph_unavailable", "Kein Graph-Laufzeitsystem aktiv")


def _unknown_graph(request: web.Request, graph: str) -> web.Response:
    """404 when ``graph`` is not the loaded active graph."""

    config = current_config(request.app)
    known = graph == lim.GRAPH_STANDARD_ID or graph in config.graphs
    if known:
        return json_error(404, "unknown_graph", f"Graph {graph!r} ist nicht aktiv")
    return json_error(404, "unknown_graph", f"Graph {graph!r} ist unbekannt")


async def post_watch(request: web.Request) -> web.Response:
    watch = _watch(request)
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    graph = body.get("graph")
    if not isinstance(graph, str):
        return json_error(422, "invalid_graph", "graph: Kennung des Graphen erwartet")
    if graph not in watch.runtime.graphs:
        return _unknown_graph(request, graph)
    return web.json_response({"graph": graph, "expires_in": watch.lease(graph)})


async def get_state(request: web.Request) -> web.Response:
    watch = _watch(request)
    runtime = watch.runtime
    wanted = request.query.get("graph")
    if wanted is not None and wanted not in runtime.graphs:
        return _unknown_graph(request, wanted)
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


async def post_standard_reset(request: web.Request) -> web.Response:
    """Remove stored ``graphs.standard`` so the built-in graph applies again."""

    store = require_store(request)
    if lim.GRAPH_STANDARD_ID not in store.config.graphs:
        return web.json_response(
            {
                "reset": False,
                "generation": store.generation,
                "detail": localize_detail(
                    "Es gilt bereits die Vorgabe", request_language.get(), "already_default"
                ),
            }
        )
    try:
        config = await store.apply(
            {"graphs": {lim.GRAPH_STANDARD_ID: None}},
            allow_remove_standard=True,
        )
    except ApplyBusy as exc:
        return json_error(409, "apply_busy", str(exc))
    except StaleConfig as exc:
        return web.json_response(
            {
                "error": "stale_config",
                "detail": localize_detail(str(exc), request_language.get(), "stale_config"),
                "generation": exc.current,
            },
            status=412,
        )
    except Exception as exc:
        return apply_error(exc)
    bus = request.app.get(BUS_KEY)
    if bus is not None:
        bus.publish({"type": "config", "data": {"generation": store.generation}})
    return web.json_response(
        {
            "reset": True,
            "generation": store.generation,
            "config": redacted_config(config),
        }
    )


def register(app: web.Application) -> None:
    app.router.add_get("/api/graph/nodes", get_nodes)
    app.router.add_get("/api/graph/standard", get_standard)
    app.router.add_post("/api/graph/standard/reset", post_standard_reset)
    app.router.add_post("/api/graph/watch", post_watch)
    app.router.add_get("/api/graph/state", get_state)
