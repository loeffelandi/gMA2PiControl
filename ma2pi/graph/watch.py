"""``GraphWatch``: live values of the graphs for the editor, only while someone looks.

A client takes a lease (``lease``, ten seconds) for one graph; while any lease
is alive ``pump`` publishes the node outputs that changed since the last
message, at most once per call (the web service calls it every 100 ms, so at
most ten messages per second however fast the inputs run).

Pulses and encoder steps are gone again when an evaluation ends, so a sample of
the outputs never sees them.  While a graph is watched they are collected
between two messages and sent as ``events``: a pulse as ``true``, steps summed.

Every output change is also appended to ``changes`` in evaluation order, each
with a wall-clock ``ts``, so the editor can show a causal log.  Existing
``nodes`` / ``signals`` / ``events`` fields stay as they were.
"""

from __future__ import annotations

import time
from typing import Any, Callable

from .evaluate import NodeRt
from .runtime import GraphRuntime
from .types import DELTA, PULSE

LEASE_SECONDS = 10.0
PUMP_INTERVAL = 0.1
#: Cap per graph between two pumps, so a stalled client cannot grow the buffer.
CHANGE_LIMIT = 200


class GraphWatch:
    def __init__(
        self,
        runtime: GraphRuntime,
        publish: Callable[[dict[str, Any]], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
        stamp: Callable[[], float] | None = None,
    ) -> None:
        self.runtime = runtime
        self.publish = publish
        self._clock = clock
        self._stamp = stamp or time.time
        self._leases: dict[str, float] = {}
        self._sent: dict[str, dict[str, dict[str, Any]]] = {}
        self._signals: dict[str, Any] | None = None
        self._events: dict[str, dict[str, dict[str, Any]]] = {}
        self._changes: dict[str, list[dict[str, Any]]] = {}
        runtime.add_change_listener(self._seen)

    def _seen(self, node: NodeRt, port: str, value: Any) -> None:
        graph = node.graph_id
        if graph not in self._leases:
            return
        kind = node.port_types.get(port)
        stored = True if kind == PULSE else value
        log = self._changes.setdefault(graph, [])
        if len(log) < CHANGE_LIMIT:
            log.append({"ts": self._stamp(), "node": node.id, "port": port, "value": stored})
        if kind not in (PULSE, DELTA):
            return
        ports = self._events.setdefault(graph, {}).setdefault(node.id, {})
        ports[port] = True if kind == PULSE else ports.get(port, 0.0) + value

    def lease(self, graph: str) -> float:
        """Watch ``graph`` for ``LEASE_SECONDS``; returns the lease length."""

        if graph not in self._leases or self._leases[graph] < self._clock():
            self._sent.pop(graph, None)  # a new watcher gets the full picture first
            self._events.pop(graph, None)
            self._changes.pop(graph, None)
        self._leases[graph] = self._clock() + LEASE_SECONDS
        return LEASE_SECONDS

    def watched(self) -> list[str]:
        now = self._clock()
        for graph in [g for g, until in self._leases.items() if until < now]:
            del self._leases[graph]
            self._sent.pop(graph, None)
            self._events.pop(graph, None)
            self._changes.pop(graph, None)
        return sorted(self._leases)

    def values(self, graph: str) -> dict[str, dict[str, Any]] | None:
        """Outputs of every node of ``graph``, or ``None`` when it is not loaded."""

        loaded = self.runtime.graphs.get(graph)
        if loaded is None:
            return None
        return {node.id: dict(node.out) for node in loaded.order}

    def pump(self) -> int:
        """Publish what changed for every watched graph; returns the number of messages."""

        sent = 0
        for graph in self.watched():
            current = self.values(graph)
            if current is None:
                continue
            before = self._sent.get(graph, {})
            changed = {
                nid: out
                for nid, out in current.items()
                if before.get(nid) != out
            }
            signals = dict(self.runtime.signals)
            events = self._events.pop(graph, {})
            changes = self._changes.pop(graph, [])
            if not changed and not events and not changes and signals == self._signals:
                continue
            self._sent[graph] = current
            self._signals = signals
            if self.publish is not None:
                data: dict[str, Any] = {
                    "graph": graph,
                    "nodes": changed,
                    "signals": signals,
                    "ts": self._stamp(),
                }
                if events:
                    data["events"] = events
                if changes:
                    data["changes"] = changes
                self.publish({"type": "graph_signals", "data": data})
            sent += 1
        return sent
