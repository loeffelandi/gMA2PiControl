"""One evaluation of one graph: the dirty cone in plan order, then the effects."""

from __future__ import annotations

import logging
from collections import deque
from typing import Any, Callable

from ..config import limits as lim
from .effects import Effect
from .types import BOOL, DELTA, EFFECT, PULSE, STATE, NodeType, default_value

LOGGER = logging.getLogger("ma2pi.graph")


def coerce(signal: str, value: Any) -> Any:
    if signal in (BOOL, PULSE):
        return bool(value)
    return float(value)


class NodeRt:
    """A node of a loaded graph: parameters, state, wiring and current outputs."""

    __slots__ = (
        "graph_id", "id", "type", "params", "state", "idx", "owner", "evaluate",
        "port_types", "out", "prev", "sources", "fan", "changed", "wake_at", "sent",
    )

    def __init__(self, graph_id: str, node_id: str, node_type: NodeType, params: dict, ports, idx: int):
        self.graph_id = graph_id
        self.id = node_id
        self.type = node_type
        self.params = params
        self.state: dict[str, Any] = {}
        self.idx = idx
        self.owner = f"graph:{graph_id}.{node_id}"
        self.evaluate = node_type.evaluate
        self.port_types = {p.name: p.type for p in ports}
        self.out = {p.name: default_value(p.type) for p in ports if p.direction == "out"}
        self.prev: dict[str, Any] = dict(self.out)
        self.sources: dict[str, tuple["NodeRt", str, bool]] = {}
        self.fan: dict[str, list[tuple["NodeRt", str, bool]]] = {}
        self.changed: set[str] = set()
        self.wake_at: float | None = None
        self.sent: deque[float] = deque(maxlen=lim.EFFECT_RATE_PER_SECOND)


class GraphRt:
    """A loaded graph; ``order`` is the plan, ``fault`` the reason it was shut down."""

    def __init__(self, graph_id: str, title: str, enabled: bool) -> None:
        self.id = graph_id
        self.title = title
        self.enabled = enabled
        self.order: list[NodeRt] = []
        self.by_id: dict[str, NodeRt] = {}
        self.dirty: set[int] = set()
        #: targets of delayed wires whose source changed; they see it in the next evaluation
        self.pending: set[int] = set()
        self.transients: list[tuple[NodeRt, str]] = []
        self.delayed_sources: list[NodeRt] = []
        self.timed: list[NodeRt] = []
        self.fault: str | None = None
        #: observe-only: evaluated for the live view, but takes nothing and does nothing
        self.shadow = False
        self.dropped = 0
        self.last_warn = -1e9


class NodeCtx:
    """What ``NodeType.evaluate`` sees; one instance is reused for every node."""

    def __init__(self, evaluator: "Evaluator") -> None:
        self._ev = evaluator
        self.node: NodeRt
        self.graph: GraphRt
        self.now = 0.0
        self.settle = False
        self.event: Any = None

    @property
    def params(self) -> dict:
        return self.node.params

    @property
    def state(self) -> dict:
        return self.node.state

    @property
    def owner(self) -> str:
        return self.node.owner

    @property
    def graph_id(self) -> str:
        return self.graph.id

    @property
    def node_id(self) -> str:
        return self.node.id

    def port_type(self, port: str) -> str:
        return self.node.port_types[port]

    def connected(self, port: str) -> bool:
        return port in self.node.sources

    def get(self, port: str) -> Any:
        source = self.node.sources.get(port)
        if source is None:
            return default_value(self.node.port_types[port])
        node, name, delayed = source
        return node.prev[name] if delayed else node.out[name]

    def changed(self, port: str) -> bool:
        return self.settle or port in self.node.changed

    def set(self, port: str, value: Any) -> None:
        self._ev.put(self.graph, self.node, port, value)

    def wake(self, at: float) -> None:
        self.node.wake_at = at

    def emit(self, effect: Effect) -> None:
        if self.settle and self.node.type.kind == EFFECT:
            return
        self._ev.effects.append(effect)

    def allow(self) -> bool:
        """The effect brake: at most ``EFFECT_RATE_PER_SECOND`` per second and output."""

        sent = self.node.sent
        if len(sent) < sent.maxlen or self.now - sent[0] >= 1.0:
            sent.append(self.now)
            return True
        graph = self.graph
        graph.dropped += 1
        if self.now - graph.last_warn >= 1.0:
            graph.last_warn = self.now
            LOGGER.warning(
                "Graph %s Knoten %s: Wirkung verworfen (mehr als %d pro Sekunde, %d insgesamt)",
                graph.id, self.node.id, lim.EFFECT_RATE_PER_SECOND, graph.dropped,
            )
        return False


class Evaluator:
    """Runs evaluations; ``on_change`` sees every changed output (for watchers)."""

    def __init__(self, on_change: Callable[[NodeRt, str, Any], None] | None = None) -> None:
        self.effects: list[Effect] = []
        self.ctx = NodeCtx(self)
        self.on_change = on_change

    def put(self, graph: GraphRt, node: NodeRt, port: str, value: Any) -> None:
        signal = node.port_types[port]
        value = coerce(signal, value)
        if signal in (PULSE, DELTA):
            if not value:
                return
            node.out[port] = value
            graph.transients.append((node, port))
        else:
            if node.out[port] == value:
                return
            node.out[port] = value
        for target, name, delayed in node.fan.get(port, ()):
            if delayed:
                graph.pending.add(target.idx)
            else:
                target.changed.add(name)
                graph.dirty.add(target.idx)
        if self.on_change is not None:
            self.on_change(node, port, value)

    def run(
        self,
        graph: GraphRt,
        now: float,
        *,
        settle: bool = False,
        event: Any = None,
    ) -> list[Effect]:
        """Evaluate the dirty cone (everything when ``settle``); return the effects."""

        self.effects = []
        graph.dirty |= graph.pending
        graph.pending = set()
        ctx = self.ctx
        ctx.graph, ctx.now, ctx.settle, ctx.event = graph, now, settle, event
        limit = max(10, lim.GRAPH_STEP_FACTOR * len(graph.order))
        steps = 0
        current: NodeRt | None = None
        try:
            for node in graph.order:
                if node.evaluate is None or not (settle or node.idx in graph.dirty):
                    continue
                steps += 1
                if steps > limit:
                    raise RuntimeError(f"mehr als {limit} Schritte in einer Auswertung")
                current = node
                node.wake_at = None
                ctx.node = node
                node.evaluate(ctx)
        except Exception as exc:  # a node must not take the daemon down
            graph.fault = f"{current.id if current else '?'}: {exc}"
            LOGGER.exception("Graph %s Knoten %s gestört", graph.id, current.id if current else "?")
            self.effects = []
        finally:
            self._finish(graph)
        return self.effects

    def _finish(self, graph: GraphRt) -> None:
        for node in graph.delayed_sources:
            node.prev = dict(node.out)
        for node, port in graph.transients:
            node.out[port] = default_value(node.port_types[port])
        graph.transients.clear()
        graph.dirty.clear()
        for node in graph.order:
            if node.changed:
                node.changed.clear()


def carry_state(old: NodeRt | None, new: NodeRt) -> None:
    """Keep a state node's value over a swap if id, type and parameters are unchanged."""

    if (
        old is not None
        and new.type.kind == STATE
        and old.type.id == new.type.id
        and old.params == new.params
    ):
        new.state = old.state

