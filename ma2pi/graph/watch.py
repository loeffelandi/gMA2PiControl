"""``GraphWatch``: live values of the graphs for the editor, only while someone looks.

A client takes a lease (``lease``, ten seconds) for one graph; while any lease
is alive ``pump`` publishes the node outputs that changed since the last
message, at most once per call (the web service calls it every 100 ms, so at
most ten messages per second however fast the inputs run).
"""

from __future__ import annotations

import time
from typing import Any, Callable

from .runtime import GraphRuntime

LEASE_SECONDS = 10.0
PUMP_INTERVAL = 0.1


class GraphWatch:
    def __init__(
        self,
        runtime: GraphRuntime,
        publish: Callable[[dict[str, Any]], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.runtime = runtime
        self.publish = publish
        self._clock = clock
        self._leases: dict[str, float] = {}
        self._sent: dict[str, dict[str, dict[str, Any]]] = {}
        self._signals: dict[str, Any] | None = None

    def lease(self, graph: str) -> float:
        """Watch ``graph`` for ``LEASE_SECONDS``; returns the lease length."""

        if graph not in self._leases or self._leases[graph] < self._clock():
            self._sent.pop(graph, None)  # a new watcher gets the full picture first
        self._leases[graph] = self._clock() + LEASE_SECONDS
        return LEASE_SECONDS

    def watched(self) -> list[str]:
        now = self._clock()
        for graph in [g for g, until in self._leases.items() if until < now]:
            del self._leases[graph]
            self._sent.pop(graph, None)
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
            if not changed and signals == self._signals:
                continue
            self._sent[graph] = current
            self._signals = signals
            if self.publish is not None:
                self.publish(
                    {"type": "graph_signals", "data": {"graph": graph, "nodes": changed, "signals": signals}}
                )
            sent += 1
        return sent
