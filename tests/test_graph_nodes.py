"""Node behaviour: event sequence in, effect/output sequence out."""

from __future__ import annotations

import pytest

from ma2pi.events import InputEvent

from .graph_helpers import graph_config, key, make_graph, runtime_for, turn

DEV = "cherry-g86"
ASL = "asl-mk2-e4b3"


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def build(make_config, nodes, wires, clock=None):
    config = graph_config(make_config, {"g": make_graph(nodes, wires)})
    return runtime_for(config, clock=clock)


def out(runtime, node, port):
    return runtime.graphs["g"].by_id[node].out[port]


def ctrl(control="fix", **extra):
    return {"type": "input.control", "control": control, **extra}


def test_control_held_pressed_released(make_config):
    runtime, _ = build(
        make_config,
        {"k": ctrl(), "l": {"type": "debug.log", "label": "x"}},
        {"l.in": "k.held"},
    )
    runtime.on_event(key("fix", 1), 0.0)
    assert out(runtime, "k", "held") is True
    runtime.on_event(key("fix", 0), 0.0)
    assert out(runtime, "k", "held") is False
    assert out(runtime, "k", "pressed") is False  # pulses never rest


def test_held_stays_until_the_last_device_releases(make_config):
    runtime, _ = build(make_config, {"k": ctrl(), "o": {"type": "ma.hardkey", "hardkey": "FIX"}}, {"o.in": "k.held"})
    runtime.on_event(key("fix", 1, "a"), 0.0)
    runtime.on_event(key("fix", 1, "b"), 0.0)
    runtime.on_event(key("fix", 0, "a"), 0.0)
    assert out(runtime, "k", "held") is True
    runtime.on_event(key("fix", 0, "b"), 0.0)
    assert out(runtime, "k", "held") is False


def test_device_filter(make_config):
    runtime, sinks = build(
        make_config,
        {"k": ctrl(device=DEV), "o": {"type": "ma.hardkey", "hardkey": "FIX"}},
        {"o.in": "k.held"},
    )
    runtime.on_event(key("fix", 1, "other"), 0.0)
    assert sinks.take() == []
    runtime.on_event(key("fix", 1, DEV), 0.0)
    assert sinks.take() == [("key_press", "graph:g.o", "FIX")]


def test_hardkey_output_press_and_release(make_config):
    runtime, sinks = build(make_config, {"k": ctrl(), "o": {"type": "ma.hardkey", "hardkey": "Fix"}}, {"o.in": "k.held"})
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    assert sinks.take() == [("key_press", "graph:g.o", "FIX"), ("key_release", "graph:g.o", "FIX")]


def test_toggle_flips_and_reset_beats_set(make_config):
    runtime, _ = build(
        make_config,
        {"a": ctrl("fix"), "b": ctrl("go_plus"), "t": {"type": "state.toggle"}},
        {"t.toggle": "a.pressed"},
    )
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    assert out(runtime, "t", "out") is True
    runtime.on_event(key("fix", 1), 0.0)
    assert out(runtime, "t", "out") is False
    both, _ = build(
        make_config,
        {"a": ctrl("fix"), "t": {"type": "state.toggle", "initial": True}},
        {"t.set": "a.pressed", "t.reset": "a.pressed"},
    )
    both.on_event(key("fix", 1), 0.0)
    assert out(both, "t", "out") is False


def test_cycle_wraps_and_stops_at_the_edge(make_config):
    runtime, _ = build(
        make_config,
        {"k": ctrl(), "c": {"type": "state.cycle", "count": 3}},
        {"c.next": "k.pressed"},
    )
    seen = []
    for _ in range(3):
        runtime.on_event(key("fix", 1), 0.0)
        runtime.on_event(key("fix", 0), 0.0)
        seen.append(out(runtime, "c", "index"))
    assert seen == [1.0, 2.0, 0.0]
    clamp, _ = build(
        make_config,
        {"k": ctrl(), "c": {"type": "state.cycle", "count": 2, "wrap": False}},
        {"c.next": "k.pressed"},
    )
    for _ in range(3):
        clamp.on_event(key("fix", 1), 0.0)
        clamp.on_event(key("fix", 0), 0.0)
    assert out(clamp, "c", "index") == 1.0


def test_logic_or_and_not_edge_compare(make_config):
    runtime, _ = build(
        make_config,
        {
            "a": ctrl("fix"), "b": ctrl("go_plus"),
            "or": {"type": "logic.or"}, "not": {"type": "logic.not"},
            "e": {"type": "logic.edge"},
            "t": {"type": "state.cycle", "count": 4},
            "cmp": {"type": "logic.compare", "op": "eq", "threshold": 2},
        },
        {"or.in1": "a.held", "or.in2": "b.held", "not.in": "or.out", "e.in": "or.out",
         "t.next": "e.rising", "cmp.in": "t.index"},
    )
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("go_plus", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    assert out(runtime, "or", "out") is True and out(runtime, "not", "out") is False
    runtime.on_event(key("go_plus", 0), 0.0)
    assert out(runtime, "or", "out") is False
    assert out(runtime, "t", "index") == 1.0  # one rising edge only
    runtime.on_event(key("fix", 1), 0.0)
    assert out(runtime, "t", "index") == 2.0 and out(runtime, "cmp", "out") is True


def test_table_keeps_the_last_valid_value_and_select_picks_input(make_config):
    runtime, _ = build(
        make_config,
        {
            "k": ctrl(),
            "c": {"type": "state.cycle", "count": 3},
            "tab": {"type": "route.table", "values": [48, 8]},
            "x": {"type": "input.constant", "kind": "number", "number": 5.0},
            "y": {"type": "input.constant", "kind": "number", "number": 9.0},
            "sel": {"type": "route.select", "signal": "number", "selector": "bool", "inputs": 2},
        },
        {"c.next": "k.pressed", "tab.index": "c.index", "sel.in1": "x.out", "sel.in2": "y.out", "sel.select": "k.held"},
    )
    assert out(runtime, "tab", "out") == 48.0 and out(runtime, "sel", "out") == 5.0
    runtime.on_event(key("fix", 1), 0.0)
    assert out(runtime, "tab", "out") == 8.0 and out(runtime, "sel", "out") == 9.0
    runtime.on_event(key("fix", 0), 0.0)
    runtime.on_event(key("fix", 1), 0.0)  # index 2 is outside the table
    assert out(runtime, "tab", "out") == 8.0


def test_scale_with_input_factor(make_config):
    runtime, sinks = build(
        make_config,
        {
            "e": ctrl("encoder.1", device=ASL),
            "f": {"type": "input.constant", "kind": "number", "number": 0.25},
            "s": {"type": "route.scale"},
            "t": {"type": "encoder.target", "slot": 1},
        },
        {"s.in": "e.delta", "s.factor": "f.out", "t.in": "s.out"},
    )
    runtime.on_event(turn("encoder.1", 1, ASL), 0.0)
    assert sinks.take() == [("encoder_turn", "graph:g.t", 1, None, 0.25, False, 1.0)]


def test_constant_true_at_start_sends_nothing(make_config):
    _, sinks = build(
        make_config,
        {"c": {"type": "input.constant"}, "o": {"type": "ma.hardkey", "hardkey": "FIX"}},
        {"o.in": "c.out"},
    )
    assert sinks.take() == []


def test_command_and_screen_shortcut_fire_once_per_pulse(make_config):
    runtime, sinks = build(
        make_config,
        {"k": ctrl(), "c": {"type": "ma.command", "text": "Go+"}, "s": {"type": "ma.screen_shortcut", "screen": 3}},
        {"c.in": "k.pressed", "s.in": "k.released"},
    )
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    assert sinks.take() == [("command", "Go+"), ("screen_shortcut", 3)]


def test_encoder_target_screen_input_and_resolution(make_config):
    runtime, sinks = build(
        make_config,
        {"e": ctrl("encoder.2", device=ASL), "m": ctrl("ma"), "t": {"type": "encoder.target", "slot": 2}},
        {"t.in": "e.delta", "t.screen": "m.held"},
    )
    runtime.on_event(turn("encoder.2", 3, ASL), 0.0)
    runtime.on_event(key("ma", 1), 0.0)
    runtime.on_event(turn("encoder.2", -1, ASL), 0.0)
    assert sinks.take() == [
        ("encoder_turn", "graph:g.t", 2, None, 3.0, False, 1.0),
        ("encoder_turn", "graph:g.t", 2, None, -1.0, True, 1.0),
    ]


def test_encoder_click_keeps_its_target(make_config):
    runtime, sinks = build(
        make_config,
        {"k": ctrl("fix"), "m": ctrl("ma"), "c": {"type": "encoder.press", "slot": 1}},
        {"c.in": "k.held", "c.screen": "m.held"},
    )
    runtime.on_event(key("ma", 1), 0.0)
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("ma", 0), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    assert sinks.take() == [
        ("encoder_press", "graph:g.c", 1, True, True),
        ("encoder_press", "graph:g.c", 1, True, False),
    ]


def test_cycle_resolution_ignores_screen_targets(make_config):
    runtime, sinks = build(
        make_config,
        {"k": ctrl(), "m": ctrl("ma"), "r": {"type": "encoder.cycle_resolution", "slot": 2}},
        {"r.in": "k.pressed", "r.screen": "m.held"},
    )
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    runtime.on_event(key("ma", 1), 0.0)
    runtime.on_event(key("fix", 1), 0.0)
    assert sinks.take() == [("encoder_resolution", 2, False)]


def test_playback_button_and_fader(make_config):
    runtime, sinks = build(
        make_config,
        {
            "k": ctrl(),
            "f": ctrl("mcf_fader_1", device="midicraft-fade"),
            "b": {"type": "playback.button", "executor": 5, "button": 2, "transport": "web"},
            "p": {"type": "playback.fader", "executor": 7, "page": 2},
        },
        {"b.in": "k.held", "p.in": "f.value"},
    )
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    runtime.on_event(InputEvent("value", "mcf_fader_1", 0.75, "midicraft-fade"), 0.0)
    assert sinks.take() == [
        ("playback_button", "graph:g.b", "current", 5, 2, "web", True),
        ("playback_button", "graph:g.b", "current", 5, 2, "web", False),
        ("playback_fader", "graph:g.p", 2, 7, 0.75),
    ]


def test_notes_have_no_effect(make_config):
    runtime, sinks = build(make_config, {"n": {"type": "meta.note", "text": "hi"}}, {})
    runtime.on_event(key("fix", 1), 0.0)
    assert sinks.take() == []
