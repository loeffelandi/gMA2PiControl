"""Helpers for the signal graph tests: build a config with graphs, record sinks."""

from __future__ import annotations

from typing import Any

from ma2pi.events import InputEvent
from ma2pi.graph.runtime import GraphRuntime
from ma2pi.graph.validate import validate_config


class RecordingSinks:
    """Records every sink call as ``(name, args)``; ``send=False`` shows up as ``name!``."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(name)

        def record(*args, **kwargs):
            label = name if kwargs.get("send", True) else f"{name}!"
            self.calls.append((label, *args))

        return record

    def take(self) -> list[tuple]:
        calls, self.calls = self.calls, []
        return calls


def graph_config(make_config, graphs: dict[str, Any], *, standard: str = "off", mutate=None):
    """Build a config.  ``standard="on"|"off"`` is the old alias:

    * ``on`` → ``graph.active = "standard"``
    * ``off`` with graphs → ``active`` is the first graph that is not
      ``enabled=False`` (that extra key is stripped; it is not stored)
    """

    def apply(data):
        cleaned: dict[str, Any] = {}
        enabled_ids: list[str] = []
        for graph_id, item in graphs.items():
            item = dict(item)
            switched_on = item.pop("enabled", True)
            cleaned[graph_id] = item
            if switched_on:
                enabled_ids.append(graph_id)
        legal = [
            graph_id
            for graph_id in enabled_ids
            if graph_id and graph_id.replace("_", "").replace("-", "").isalnum()
            and graph_id == graph_id.lower()
            and len(graph_id) <= 48
        ]
        if standard == "on":
            active = "standard"
        elif legal:
            active = legal[0]
        else:
            active = "standard"
        data["graph"] = {"active": active}
        data["graphs"] = cleaned
        if mutate is not None:
            mutate(data)

    return make_config(apply)


def make_graph(nodes: dict[str, dict], wires: dict[str, str], **extra) -> dict:
    return {"title": extra.pop("title", "test"), "nodes": nodes, "wires": wires, **extra}


def runtime_for(config, sinks=None, clock=None) -> tuple[GraphRuntime, RecordingSinks]:
    sinks = sinks if sinks is not None else RecordingSinks()
    runtime = GraphRuntime(sinks, clock=clock or (lambda: 0.0))
    runtime.load(config, validate_config(config), 0.0)
    return runtime, sinks


def key(control: str, value: int, device: str = "cherry-g86", bank: int = 1) -> InputEvent:
    return InputEvent("key", control, value, device, bank)


def turn(control: str, delta: int, device: str = "cherry-g86", bank: int = 1) -> InputEvent:
    return InputEvent("encoder", control, delta, device, bank)
