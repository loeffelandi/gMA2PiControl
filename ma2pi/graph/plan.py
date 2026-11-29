"""Execution plan: topological order with feedback through state nodes.

A loop is allowed if it runs through a state node.  The wire that enters a
state node from inside its loop is *delayed*: it delivers the value of the
previous evaluation, so every evaluation is a single acyclic pass.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass
from typing import Mapping

from .types import STATE


class LoopError(ValueError):
    """A loop without state node; ``nodes`` are the members."""

    def __init__(self, nodes: list[str]) -> None:
        self.nodes = nodes
        super().__init__("Schleife ohne Zustandsknoten: " + ", ".join(nodes))


@dataclass(frozen=True, slots=True)
class Plan:
    order: tuple[str, ...]
    #: ``(target node, target port)`` of wires that read the previous value.
    delayed: frozenset[tuple[str, str]]


def _components(nodes: list[str], succ: Mapping[str, list[str]]) -> list[list[str]]:
    """Strongly connected components (Tarjan, iterative)."""

    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    result: list[list[str]] = []
    counter = 0
    for root in nodes:
        if root in index:
            continue
        work = [(root, iter(succ[root]))]
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on_stack.add(root)
        while work:
            node, children = work[-1]
            advanced = False
            for child in children:
                if child not in index:
                    index[child] = low[child] = counter
                    counter += 1
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, iter(succ[child])))
                    advanced = True
                    break
                if child in on_stack:
                    low[node] = min(low[node], index[child])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                members: list[str] = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    members.append(member)
                    if member == node:
                        break
                result.append(members)
    return result


def build_plan(
    kinds: Mapping[str, str],
    wires: Mapping[tuple[str, str], tuple[str, str]],
) -> Plan:
    """``kinds``: node id to node kind in declaration order.

    ``wires`` maps ``(target node, input port)`` to ``(source node, output port)``.
    """

    nodes = list(kinds)
    position = {node: index for index, node in enumerate(nodes)}
    succ: dict[str, list[str]] = {node: [] for node in nodes}
    for (target, _), (source, _) in wires.items():
        succ[source].append(target)
    delayed: set[tuple[str, str]] = set()
    for members in _components(nodes, succ):
        group = set(members)
        if len(group) < 2:
            continue
        if not any(kinds[node] == STATE for node in group):
            raise LoopError(sorted(group, key=position.get))
        for (target, port), (source, _) in wires.items():
            if source in group and target in group and kinds[target] == STATE:
                delayed.add((target, port))
    indegree = {node: 0 for node in nodes}
    forward: dict[str, list[str]] = {node: [] for node in nodes}
    for (target, port), (source, _) in wires.items():
        if (target, port) not in delayed:
            indegree[target] += 1
            forward[source].append(target)
    ready = [position[node] for node in nodes if indegree[node] == 0]
    heapq.heapify(ready)
    order: list[str] = []
    while ready:
        node = nodes[heapq.heappop(ready)]
        order.append(node)
        for target in forward[node]:
            indegree[target] -= 1
            if indegree[target] == 0:
                heapq.heappush(ready, position[target])
    if len(order) != len(nodes):
        left = [node for node in nodes if node not in set(order)]
        raise LoopError(left)
    return Plan(tuple(order), frozenset(delayed))
