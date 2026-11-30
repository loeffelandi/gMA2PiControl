"""Runtime: Weiche, timers, consume, loss handling, brake, swap, faults."""

from __future__ import annotations

import pytest

from ma2pi.events import InputEvent
from ma2pi.graph.validate import validate_config

from .graph_helpers import graph_config, key, make_graph, runtime_for, turn
from .test_graph_nodes import ASL, DEV, Clock, build, ctrl, out


def _weiche():
    return (
        {
            "x": ctrl("fix"),
            "layer": ctrl("ma"),
            "w": {"type": "route.switch", "signal": "bool", "outputs": 2},
            "a": {"type": "ma.hardkey", "hardkey": "FIX"},
            "b": {"type": "ma.hardkey", "hardkey": "SET"},
        },
        {"w.in": "x.held", "w.select": "layer.held", "a.in": "w.out0", "b.in": "w.out1"},
    )


def test_second_assignment_by_layer_key(make_config):
    nodes, wires = _weiche()
    runtime, sinks = build(make_config, nodes, wires)
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    runtime.on_event(key("ma", 1), 0.0)
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    assert sinks.take() == [
        ("key_press", "graph:g.a", "FIX"), ("key_release", "graph:g.a", "FIX"),
        ("key_press", "graph:g.b", "SET"), ("key_release", "graph:g.b", "SET"),
    ]


def test_layer_changes_while_the_key_is_held(make_config):
    nodes, wires = _weiche()
    runtime, sinks = build(make_config, nodes, wires)
    runtime.on_event(key("ma", 1), 0.0)
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("ma", 0), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    assert sinks.take() == [("key_press", "graph:g.b", "SET"), ("key_release", "graph:g.b", "SET")]


def test_switch_routes_delta_and_number_by_selector(make_config):
    runtime, sinks = build(
        make_config,
        {
            "e": ctrl("encoder.1", device=ASL), "m": ctrl("ma"),
            "w": {"type": "route.switch", "signal": "delta", "outputs": 2},
            "t0": {"type": "encoder.target", "slot": 1}, "t1": {"type": "encoder.target", "slot": 2},
        },
        {"w.in": "e.delta", "w.select": "m.held", "t0.in": "w.out0", "t1.in": "w.out1"},
    )
    runtime.on_event(turn("encoder.1", 1, ASL), 0.0)
    runtime.on_event(key("ma", 1), 0.0)
    runtime.on_event(turn("encoder.1", 1, ASL), 0.0)
    assert [call[1] for call in sinks.take()] == ["graph:g.t0", "graph:g.t1"]


def test_switch_number_keeps_the_inactive_output(make_config):
    runtime, _ = build(
        make_config,
        {
            "f": ctrl("mcf_fader_1", device="midicraft-fade"), "m": ctrl("ma"),
            "w": {"type": "route.switch", "signal": "number", "outputs": 2},
        },
        {"w.in": "f.value", "w.select": "m.held"},
    )
    runtime.on_event(InputEvent("value", "mcf_fader_1", 0.5, "midicraft-fade"), 0.0)
    runtime.on_event(key("ma", 1), 0.0)
    runtime.on_event(InputEvent("value", "mcf_fader_1", 0.25, "midicraft-fade"), 0.0)
    assert (out(runtime, "w", "out0"), out(runtime, "w", "out1")) == (0.5, 0.25)


def test_feedback_loop_one_state_change_per_press(make_config):
    nodes = {
        "k": ctrl(),
        "t": {"type": "state.toggle"},
        "n": {"type": "logic.not"},
        "a": {"type": "logic.and"},
        "c": {"type": "input.constant"},
        "p": {"type": "debug.log"},
    }
    wires = {"t.toggle": "k.pressed", "n.in": "t.out", "a.in1": "n.out", "a.in2": "c.out", "t.set": "k.pressed", "p.in": "a.out"}
    # the pulse feeds toggle and set in the same evaluation; set wins over toggle
    runtime, _ = build(make_config, nodes, wires)
    runtime.on_event(key("fix", 1), 0.0)
    assert out(runtime, "t", "out") is True
    runtime.on_event(key("fix", 0), 0.0)
    runtime.on_event(key("fix", 1), 0.0)
    assert out(runtime, "t", "out") is True


def test_delayed_feedback_arrives_in_the_next_evaluation(make_config):
    nodes = {"k": ctrl(), "t": {"type": "state.toggle"}, "n": {"type": "logic.not"}, "e": {"type": "logic.edge"}}
    wires = {"t.toggle": "k.pressed", "n.in": "t.out", "e.in": "n.out", "t.reset": "e.falling"}
    runtime, _ = build(make_config, nodes, wires)
    order = [node.id for node in runtime.graphs["g"].order]
    assert order.index("t") < order.index("n") < order.index("e")
    runtime.on_event(key("fix", 1), 0.0)
    assert out(runtime, "t", "out") is True  # the reset travels one evaluation behind
    runtime.on_event(key("fix", 0), 0.0)
    assert out(runtime, "t", "out") is False


def test_clock_blinks_and_stops(make_config):
    clock = Clock()
    runtime, _ = build(
        make_config,
        {"k": ctrl(), "c": {"type": "input.timer", "interval_ms": 500}, "p": {"type": "debug.log"}},
        {"c.enable": "k.held", "p.in": "c.phase"},
        clock,
    )
    runtime.on_event(key("fix", 1), 0.0)
    phases = []
    for step in range(1, 5):
        runtime.tick(step * 0.5)
        phases.append(out(runtime, "c", "phase"))
    assert phases == [True, False, True, False]
    runtime.tick(2.6)
    runtime.on_event(key("fix", 0), 2.6)
    assert out(runtime, "c", "phase") is False
    runtime.tick(10.0)
    assert out(runtime, "c", "phase") is False


def test_delay_long_press_and_short_press(make_config):
    nodes = {"k": ctrl(), "d": {"type": "state.delay", "on_ms": 800}, "o": {"type": "ma.hardkey", "hardkey": "FIX"}}
    runtime, sinks = build(make_config, nodes, {"d.in": "k.held", "o.in": "d.out"})
    runtime.on_event(key("fix", 1), 0.0)
    runtime.tick(0.5)
    runtime.on_event(key("fix", 0), 0.6)
    runtime.tick(2.0)
    assert sinks.take() == []
    runtime.on_event(key("fix", 1), 3.0)
    runtime.tick(3.9)
    runtime.on_event(key("fix", 0), 4.0)
    assert sinks.take() == [("key_press", "graph:g.o", "FIX"), ("key_release", "graph:g.o", "FIX")]


def test_tick_does_nothing_while_frozen(make_config):
    runtime, sinks = build(
        make_config,
        {"c": {"type": "input.timer", "interval_ms": 100}, "o": {"type": "ma.command", "text": "x"}},
        {"o.in": "c.tick"},
    )
    runtime.frozen = True
    runtime.tick(5.0)
    assert sinks.take() == []


def test_consume_takes_the_control_and_reading_does_not(make_config):
    runtime, sinks = build(make_config, {"k": ctrl(consume=True)}, {})
    assert runtime.on_event(key("fix", 1), 0.0) is True
    assert runtime.on_event(key("fix", 0), 0.0) is True
    assert runtime.on_event(key("go_plus", 1), 0.0) is False
    reading, _ = build(make_config, {"k": ctrl()}, {})
    assert reading.on_event(key("fix", 1), 0.0) is False
    assert out(reading, "k", "held") is True


def test_consume_follows_the_press_for_the_release(make_config):
    runtime, _ = build(make_config, {"k": ctrl(consume=True, device=DEV)}, {})
    assert runtime.on_event(key("fix", 1, "other"), 0.0) is False
    assert runtime.on_event(key("fix", 1, DEV), 0.0) is True
    assert runtime.on_event(key("fix", 0, "other"), 0.0) is False
    assert runtime.on_event(key("fix", 0, DEV), 0.0) is True


def test_default_mapping_re_injects_the_original_event(make_config):
    runtime, sinks = build(
        make_config,
        {"k": ctrl(consume=True), "d": {"type": "mapping.default", "signal": "bool"}},
        {"d.in": "k.held"},
    )
    runtime.on_event(key("fix", 1, "dev-a", 3), 0.0)
    runtime.on_event(key("fix", 0, "dev-a", 3), 0.0)
    assert sinks.take() == [
        ("default_event", InputEvent("key", "fix", 1, "dev-a", 3)),
        ("default_event", InputEvent("key", "fix", 0, "dev-a", 3)),
    ]


def test_device_lost_releases_without_a_released_pulse(make_config):
    nodes = {
        "k": ctrl(),
        "t": {"type": "state.toggle"},
        "o": {"type": "ma.hardkey", "hardkey": "FIX"},
    }
    runtime, sinks = build(make_config, nodes, {"t.toggle": "k.released", "o.in": "k.held"})
    runtime.on_event(key("fix", 1), 0.0)
    runtime.device_lost(DEV)
    assert sinks.take() == [("key_press", "graph:g.o", "FIX"), ("key_release", "graph:g.o", "FIX")]
    assert out(runtime, "t", "out") is False and out(runtime, "k", "held") is False


def test_connection_loss_is_local_and_keeps_state(make_config):
    nodes = {"k": ctrl("fix"), "m": ctrl("ma"), "t": {"type": "state.toggle"}, "o": {"type": "ma.hardkey", "hardkey": "FIX"}}
    runtime, sinks = build(make_config, nodes, {"t.toggle": "k.pressed", "o.in": "m.held"})
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    runtime.on_event(key("ma", 1), 0.0)
    sinks.take()
    runtime.connection_lost(1.0)
    assert sinks.take() == [("key_release!", "graph:g.o", "FIX")]
    assert out(runtime, "t", "out") is True  # the toggle survives
    assert out(runtime, "m", "held") is False


def test_learn_start_clears_held_once(make_config):
    runtime, sinks = build(make_config, {"k": ctrl(), "o": {"type": "ma.hardkey", "hardkey": "FIX"}}, {"o.in": "k.held"})
    runtime.on_event(key("fix", 1), 0.0)
    sinks.take()
    runtime.suspend(1.0)
    runtime.suspend(1.1)
    assert sinks.take() == [("key_release", "graph:g.o", "FIX")]


def test_effect_brake_limits_a_fast_clock(make_config):
    clock = Clock()
    runtime, sinks = build(
        make_config,
        {"c": {"type": "input.timer", "interval_ms": 50}, "o": {"type": "ma.command", "text": "x"}},
        {"o.in": "c.tick"},
        clock,
    )
    for step in range(1, 101):  # 5 s of 50 ms ticks (20 per second)
        runtime.tick(step * 0.05)
    sent = len(sinks.take())
    assert 45 <= sent <= 55  # 10 per second over five seconds


def test_release_passes_the_brake(make_config):
    nodes = {"k": ctrl(), "o": {"type": "ma.hardkey", "hardkey": "FIX"}}
    runtime, sinks = build(make_config, nodes, {"o.in": "k.held"})
    for second in range(10):  # ten fast presses use up the budget
        runtime.on_event(key("fix", 1), second * 0.01)
        runtime.on_event(key("fix", 0), second * 0.01 + 0.001)
    sinks.take()
    runtime.on_event(key("fix", 1), 0.2)  # eleventh press inside a second: dropped
    runtime.on_event(key("fix", 0), 0.21)
    assert sinks.take() == []
    runtime.on_event(key("fix", 1), 2.0)
    runtime.on_event(key("fix", 0), 2.001)
    assert [call[0] for call in sinks.take()] == ["key_press", "key_release"]


def test_a_held_output_is_released_even_when_the_brake_would_drop(make_config):
    nodes = {"k": ctrl(), "o": {"type": "ma.hardkey", "hardkey": "FIX"}}
    runtime, sinks = build(make_config, nodes, {"o.in": "k.held"})
    for index in range(9):
        runtime.on_event(key("fix", 1), index * 0.01)
        runtime.on_event(key("fix", 0), index * 0.01 + 0.001)
    sinks.take()
    runtime.on_event(key("fix", 1), 0.2)  # the tenth press passes
    runtime.on_event(key("fix", 0), 0.9)
    assert [call[0] for call in sinks.take()] == ["key_press", "key_release"]


def test_key_held_during_swap_is_not_pressed_again(make_config):
    nodes = {"k": ctrl(), "o": {"type": "ma.hardkey", "hardkey": "FIX"}}
    config = graph_config(make_config, {"g": make_graph(nodes, {"o.in": "k.held"})})
    runtime, sinks = runtime_for(config)
    runtime.on_event(key("fix", 1), 0.0)
    sinks.take()
    runtime.load(config, validate_config(config), 1.0)
    assert [call[0] for call in sinks.take()] == ["release_owners"]
    assert out(runtime, "k", "held") is True
    runtime.on_event(key("fix", 0), 2.0)
    assert sinks.take() == []  # nothing was pressed, so nothing is released


def test_load_without_carry_does_not_keep_toggle_state(make_config):
    nodes = {"k": ctrl(), "t": {"type": "state.toggle"}, "l": {"type": "debug.log"}}
    config = graph_config(make_config, {"g": make_graph(nodes, {"t.toggle": "k.pressed", "l.in": "t.out"})})
    runtime, _ = runtime_for(config)
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    assert out(runtime, "t", "out") is True
    runtime.load(config, validate_config(config), 1.0, carry=False)
    assert out(runtime, "t", "out") is False
    assert runtime.register == {}


def test_swap_keeps_an_unchanged_toggle_and_resets_a_changed_one(make_config):
    def config(initial):
        nodes = {"k": ctrl(), "t": {"type": "state.toggle", "initial": initial}, "l": {"type": "debug.log"}}
        return graph_config(make_config, {"g": make_graph(nodes, {"t.toggle": "k.pressed", "l.in": "t.out"})})

    first = config(False)
    runtime, _ = runtime_for(first)
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    runtime.load(first, validate_config(first), 1.0)
    assert out(runtime, "t", "out") is True
    second = config(True)
    runtime.load(second, validate_config(second), 2.0)
    assert out(runtime, "t", "out") is True  # initial value of the new parameters
    third = config(False)
    runtime.load(third, validate_config(third), 3.0)
    assert out(runtime, "t", "out") is False


def test_led_shows_the_state_right_after_a_swap_and_only_on_change(make_config):
    nodes = {
        "k": ctrl(),
        "t": {"type": "state.toggle", "initial": True},
        "l": {"type": "led.set", "device": ASL, "note": 40, "color_on": 8, "color_off": 48, "level_on": 127, "level_off": 25},
    }
    config = graph_config(make_config, {"g": make_graph(nodes, {"t.toggle": "k.pressed", "l.on": "t.out"})})
    runtime, sinks = runtime_for(config)
    assert sinks.take() == [("led", "graph:g.l", ASL, 40, 8, 127)]
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    runtime.on_event(key("fix", 1), 0.0)
    assert [call[3:] for call in sinks.take()] == [(40, 48, 25), (40, 8, 127)]
    runtime.on_event(key("go_plus", 1), 0.0)
    assert sinks.take() == []


def test_status_signal_published_immediately(make_config):
    nodes = {"t": {"type": "state.toggle", "initial": True}, "s": {"type": "status.signal", "name": "mode"}}
    runtime, _ = build(make_config, nodes, {"s.in": "t.out"})
    assert runtime.status()["signals"] == {"mode": True}
    assert runtime.status()["graphs"]["g"] == {"active": True, "fault": None}


def test_a_failing_node_silences_only_its_graph(make_config, monkeypatch):
    nodes = {"k": ctrl(), "o": {"type": "ma.hardkey", "hardkey": "FIX"}}
    other = {"k": ctrl(), "o": {"type": "ma.hardkey", "hardkey": "SET"}}
    config = graph_config(
        make_config,
        {"bad": make_graph(nodes, {"o.in": "k.held"}), "good": make_graph(other, {"o.in": "k.held"})},
    )
    runtime, sinks = runtime_for(config)
    node = runtime.graphs["bad"].by_id["o"]

    def boom(ctx):
        raise RuntimeError("kaputt")

    node.evaluate = boom
    runtime.on_event(key("fix", 1), 0.0)
    calls = sinks.take()
    assert ("key_press", "graph:good.o", "SET") in calls
    assert ("release_owners", "graph:bad.") in calls
    status = runtime.status()["graphs"]
    assert status["bad"]["active"] is False and "kaputt" in status["bad"]["fault"]
    assert status["good"]["active"] is True
    runtime.on_event(key("fix", 0), 0.0)
    assert runtime.status()["graphs"]["good"]["fault"] is None


def test_same_event_sequence_gives_the_same_effects(make_config):
    nodes, wires = _weiche()
    sequence = [key("fix", 1), key("fix", 0), key("ma", 1), key("fix", 1), key("ma", 0), key("fix", 0)]
    results = []
    for _ in range(2):
        runtime, sinks = build(make_config, nodes, wires)
        for event in sequence:
            runtime.on_event(event, 0.0)
        results.append(sinks.take())
    assert results[0] == results[1] and results[0]


def test_executor_state_feeds_led_and_validity(make_config):
    nodes = {
        "e": {"type": "input.executor", "executor": 4},
        "l": {"type": "led.set", "device": ASL, "note": 41, "color_on": 8, "color_off": 0, "level_on": 127, "level_off": 0},
    }
    config = graph_config(make_config, {"g": make_graph(nodes, {"l.on": "e.running"})})
    runtime, sinks = runtime_for(config)
    assert runtime.executor_targets() == {("current", 4)}
    sinks.take()
    runtime.executor_update("current", 4, running=True, fader=0.5, color=3, valid=True, now=1.0)
    assert sinks.take() == [("led", "graph:g.l", ASL, 41, 8, 127)]
    runtime.executor_update("current", 4, running=False, fader=0.0, color=0, valid=False, now=2.0)
    assert [call[3:] for call in sinks.take()] == [(41, 0, 0)]


def test_disabled_graph_does_nothing_and_takes_no_control(make_config):
    nodes = {"k": ctrl(consume=True), "o": {"type": "ma.hardkey", "hardkey": "FIX"}}
    config = graph_config(make_config, {"g": make_graph(nodes, {"o.in": "k.held"}, enabled=False)})
    runtime, sinks = runtime_for(config)
    assert runtime.on_event(key("fix", 1), 0.0) is False
    assert sinks.take() == []
