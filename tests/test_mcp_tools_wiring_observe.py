"""MCP ``wiring_observe``: own runtime listener, window 0–10 s, GraphWatch untouched."""

from __future__ import annotations

from pathlib import Path

import pytest

from ma2pi.graph.runtime import GraphRuntime
from ma2pi.graph.validate import validate_config
from ma2pi.graph.watch import GraphWatch
from ma2pi.mcp.context import ToolContext
from ma2pi.mcp.protocol import ToolError
from ma2pi.mcp.tools.wiring_observe import wiring_observe_tools
from ma2pi.web import create_app

from .graph_helpers import graph_config, key, make_graph, turn
from .test_graph_nodes import ASL, ctrl


def _app(config, **kwargs):
    return create_app(config, dist_dir=Path("/nonexistent"), **kwargs)


def _layers(make_config, **extra):
    return graph_config(
        make_config,
        {
            "layers": make_graph(
                {"k": ctrl("asl_click_1"), "t": {"type": "state.toggle"}},
                {"t.toggle": "k.pressed"},
                title="Ebenen",
            )
        },
        **extra,
    )


def _live(make_config, **extra):
    config = _layers(make_config, **extra)
    runtime = GraphRuntime()
    runtime.load(config, validate_config(config), 0.0)
    return config, runtime


def _tools(config, runtime=None, *, sleep=None, now=None, watch=None):
    if watch is None and runtime is not None:
        watch = GraphWatch(runtime)
    ctx = ToolContext(_app(config, graph_watch=watch) if watch is not None else _app(config))
    tools = {tool.name: tool for tool in wiring_observe_tools(ctx, sleep=sleep, now=now)}
    return tools["wiring_observe"], watch, ctx


async def _raises(tool, arguments, *needles):
    with pytest.raises(ToolError) as raised:
        await tool.handler(arguments)
    message = str(raised.value)
    for needle in needles:
        assert needle in message
    return message


def test_wiring_observe_is_read_only(config):
    tools = wiring_observe_tools(ToolContext(_app(config)))
    assert [tool.name for tool in tools] == ["wiring_observe"]
    assert tools[0].read_only is True


def test_remove_change_listener_drops_only_that_listener():
    runtime = GraphRuntime()
    seen: list[str] = []

    def first(_node, _port, _value) -> None:
        seen.append("first")

    def second(_node, _port, _value) -> None:
        seen.append("second")

    runtime.add_change_listener(first)
    runtime.add_change_listener(second)
    assert first in runtime._listeners and second in runtime._listeners
    runtime.remove_change_listener(first)
    assert first not in runtime._listeners
    assert second in runtime._listeners
    runtime.remove_change_listener(first)
    assert second in runtime._listeners


async def test_window_zero_returns_outputs_without_waiting(make_config):
    config, runtime = _live(make_config)
    slept: list[float] = []

    async def no_sleep(seconds: float) -> None:
        slept.append(seconds)
        raise AssertionError("Fenster 0 darf nicht warten")

    tool, _, ctx = _tools(config, runtime, sleep=no_sleep)
    before = list(runtime._listeners)
    payload = await tool.handler({"graph": "layers", "seconds": 0})
    assert slept == []
    assert runtime._listeners == before
    assert payload["graph"] == "layers"
    assert payload["window_seconds"] == 0
    assert payload["generation"] == ctx.generation
    assert payload["events"] == []
    assert payload["truncated"] is False
    assert payload["state"]["k"]["held"] is False
    assert payload["state"]["k"]["pressed"] is False
    assert payload["state"]["t"]["out"] is False
    assert "signals" in payload


async def test_window_collects_pulses_and_values_then_drops_listener(make_config):
    config, runtime = _live(make_config)

    async def fire(_seconds: float) -> None:
        runtime.on_event(key("asl_click_1", 1), 0.0)
        runtime.on_event(key("asl_click_1", 0), 0.0)

    tool, _, _ = _tools(config, runtime, sleep=fire)
    before = list(runtime._listeners)
    payload = await tool.handler({"graph": "layers", "seconds": 2})
    assert runtime._listeners == before
    assert payload["window_seconds"] == 2
    events = payload["events"]
    assert any(item["node"] == "k" and item["port"] == "pressed" and item["value"] is True for item in events)
    assert any(item["node"] == "k" and item["port"] == "released" and item["value"] is True for item in events)
    assert any(item["node"] == "k" and item["port"] == "held" and item["value"] is True for item in events)
    assert any(item["node"] == "t" and item["port"] == "out" and item["value"] is True for item in events)
    assert all(isinstance(item["t_ms"], int) and item["t_ms"] >= 0 for item in events)
    assert payload["state"]["t"]["out"] is True
    assert payload["truncated"] is False


async def test_listener_removed_when_waiting_raises(make_config):
    config, runtime = _live(make_config)

    async def boom(_seconds: float) -> None:
        runtime.on_event(key("asl_click_1", 1), 0.0)
        raise RuntimeError("aborted")

    tool, watch, _ = _tools(config, runtime, sleep=boom)
    before = list(runtime._listeners)
    with pytest.raises(RuntimeError, match="aborted"):
        await tool.handler({"graph": "layers", "seconds": 1})
    assert runtime._listeners == before
    published: list[dict] = []
    watch.publish = published.append
    watch.lease("layers")
    watch.pump()
    published.clear()
    runtime.on_event(key("asl_click_1", 0), 0.0)
    watch.pump()
    assert published and published[-1]["type"] == "graph_signals"


async def test_graph_watch_keeps_events_during_and_after_observe(make_config):
    config, runtime = _live(make_config)
    published: list[dict] = []
    watch = GraphWatch(runtime, published.append)
    watch.lease("layers")
    watch.pump()
    published.clear()
    before = list(runtime._listeners)

    async def fire(_seconds: float) -> None:
        runtime.on_event(key("asl_click_1", 1), 0.0)
        watch.pump()

    tool, _, _ = _tools(config, runtime, sleep=fire, watch=watch)
    payload = await tool.handler({"graph": "layers", "seconds": 1})
    assert runtime._listeners == before
    assert any(item["port"] == "pressed" for item in payload["events"])
    assert published and published[-1]["type"] == "graph_signals"
    during = published[-1]["data"]
    assert during["graph"] == "layers"
    assert during["events"]["k"]["pressed"] is True
    published.clear()
    runtime.on_event(key("asl_click_1", 0), 0.0)
    watch.pump()
    assert published and published[-1]["data"]["events"]["k"]["released"] is True


async def test_disabled_graph_is_rejected(make_config):
    config = graph_config(
        make_config,
        {"quiet": make_graph({"k": ctrl("fix")}, {}, enabled=False)},
    )
    runtime = GraphRuntime()
    runtime.load(config, validate_config(config), 0.0)
    tool, _, _ = _tools(config, runtime)
    await _raises(
        tool,
        {"graph": "quiet"},
        "enabled = false",
        "wiring_set_enabled",
    )


async def test_standard_on_explains_mapping_and_bank_nodes(make_config):
    config, runtime = _live(make_config, standard="on")
    tool, _, _ = _tools(config, runtime)
    await _raises(
        tool,
        {"graph": "standard"},
        "Mapping",
        "Bank-Knoten",
        "nicht beobachtbar",
    )


async def test_standard_off_explains_it_is_switched_off(make_config):
    config, runtime = _live(make_config, standard="off")
    tool, _, _ = _tools(config, runtime)
    await _raises(
        tool,
        {"graph": "standard"},
        "ausgeschaltet",
        "standard_scenarios = off",
    )


async def test_unknown_graph_points_to_overview(config):
    tool, _, _ = _tools(config)
    await _raises(tool, {"graph": "does-not-exist"}, "unbekannt", "wiring_overview")


async def test_seconds_outside_range_and_wrong_type_are_rejected(make_config):
    config, runtime = _live(make_config)
    tool, _, _ = _tools(config, runtime)
    await _raises(tool, {"graph": "layers", "seconds": -1}, "seconds", "0", "10")
    await _raises(tool, {"graph": "layers", "seconds": 11}, "seconds", "0", "10")
    await _raises(tool, {"graph": "layers", "seconds": "3"}, "seconds")
    await _raises(tool, {"graph": "layers", "seconds": True}, "seconds")
    await _raises(tool, {"graph": 1}, "graph")


async def test_event_cap_sets_truncated(make_config):
    config, runtime = _live(make_config)

    async def flood(_seconds: float) -> None:
        for _ in range(80):
            runtime.on_event(key("asl_click_1", 1), 0.0)
            runtime.on_event(key("asl_click_1", 0), 0.0)

    tool, _, _ = _tools(config, runtime, sleep=flood)
    payload = await tool.handler({"graph": "layers", "seconds": 1})
    assert payload["truncated"] is True
    assert len(payload["events"]) == 200


async def test_encoder_delta_appears_in_events(make_config):
    config = graph_config(
        make_config,
        {
            "knob": make_graph(
                {"e": ctrl("encoder.1", device=ASL)},
                {},
            )
        },
    )
    runtime = GraphRuntime()
    runtime.load(config, validate_config(config), 0.0)

    async def twist(_seconds: float) -> None:
        runtime.on_event(turn("encoder.1", 1, ASL), 0.0)

    tool, _, _ = _tools(config, runtime, sleep=twist)
    payload = await tool.handler({"graph": "knob", "seconds": 0.5})
    assert any(
        item["node"] == "e" and item["port"] == "delta" and item["value"] == 1.0
        for item in payload["events"]
    )


async def test_default_window_is_three_seconds(make_config):
    config, runtime = _live(make_config)
    slept: list[float] = []

    async def record(seconds: float) -> None:
        slept.append(seconds)

    tool, _, _ = _tools(config, runtime, sleep=record)
    payload = await tool.handler({"graph": "layers"})
    assert slept == [3]
    assert payload["window_seconds"] == 3


async def test_built_in_bank_graph_can_be_observed(make_config):
    """``standard_banks`` is run by the runtime but is not a stored graph."""

    config = _layers(make_config, standard="on")
    compiled = validate_config(config)
    runtime = GraphRuntime()
    runtime.load(config, {"standard_banks": compiled["layers"]}, 0.0)
    assert "standard_banks" in runtime.graphs
    assert "standard_banks" not in config.graphs
    tool, _, _ = _tools(config, runtime)
    payload = await tool.handler({"graph": "standard_banks", "seconds": 0})
    assert payload["graph"] == "standard_banks"
