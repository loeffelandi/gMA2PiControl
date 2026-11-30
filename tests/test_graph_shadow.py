"""The standard graph is evaluated, but only watched, while the built-in logic is on."""

from __future__ import annotations

from ma2pi.config.bindings import FINE, resolved_controls
from ma2pi.graph.runtime import GraphRuntime
from ma2pi.graph.standard import toggle_sources
from ma2pi.graph.watch import GraphWatch

from .graph_helpers import RecordingSinks, key

ASL = "asl-mk2-e4b3"


def _config(make_config, standard: str = "on"):
    def apply(data):
        data["led"].update(enabled=True, device=ASL)
        data["graph"] = {"active": "standard" if standard == "on" else "g"}
        if standard != "on":
            data["graphs"] = {"g": {"title": "leer", "nodes": {}, "wires": {}}}

    return make_config(apply)


def _loaded(config) -> tuple[GraphRuntime, RecordingSinks]:
    sinks = RecordingSinks()
    runtime = GraphRuntime(sinks, clock=lambda: 0.0)
    runtime.load_config(config, 0.0)
    return runtime, sinks


def test_the_standard_graph_is_loaded_as_shadow_while_the_builtin_logic_is_on(make_config):
    runtime, _ = _loaded(_config(make_config))
    graph = runtime.graphs["standard"]
    assert graph.shadow and graph.enabled
    assert "standard" not in runtime.status()["graphs"]


def test_the_standard_graph_is_no_shadow_when_the_logic_is_off(make_config):
    runtime, _ = _loaded(_config(make_config, "off"))
    assert "standard" not in runtime.graphs


def test_a_key_lights_the_nodes_of_the_shadow_graph(make_config):
    config = _config(make_config)
    runtime, sinks = _loaded(config)
    sinks.take()
    fine = resolved_controls(config, FINE)[0]
    watch = GraphWatch(runtime, clock=lambda: 0.0)
    watch.lease("standard")
    runtime.on_event(key(fine, 1, ASL), 0.0)
    graph = runtime.graphs["standard"]
    assert graph.by_id["fine_key1"].out["held"] is True
    assert any(c["node"] == "fine_key1" for c in watch._changes["standard"])
    runtime.on_event(key(fine, 0, ASL), 0.0)
    assert graph.by_id["fine_key1"].out["held"] is False


def test_the_shadow_graph_does_nothing_and_takes_nothing(make_config):
    config = _config(make_config)
    runtime, sinks = _loaded(config)
    sinks.take()
    controls = [c for c, _, _ in toggle_sources(config)] + list(resolved_controls(config, FINE))
    assert controls
    taken = []
    for control in controls:
        taken.append(runtime.on_event(key(control, 1, ASL), 0.0))
        runtime.on_event(key(control, 0, ASL), 0.0)
    assert taken == [False] * len(controls)  # the shadow graph does not consume
    assert sinks.take() == []  # no LED, no key, no mode change
    assert runtime.signals == {}  # the built-in logic owns the status signals
