"""``[graphs.*]``: parsing, round trip and validation with field paths."""

from __future__ import annotations

import pytest

from ma2pi.config import ConfigError, parse_config
from ma2pi.config.graphs import GraphConfig, NodeConfig
from ma2pi.graph.plan import LoopError, build_plan
from ma2pi.graph.nodes import NODE_TYPES

from .graph_helpers import graph_config, make_graph


def _key(control="fix", **extra) -> dict:
    return {"type": "input.control", "control": control, **extra}


def test_graph_round_trip_keeps_positions_and_changes_nothing(make_config):
    graphs = {
        "g": make_graph(
            {
                "k": _key(x=10.5, y=-4.0),
                "o": {"type": "ma.hardkey", "hardkey": "FIX", "x": 300, "y": 20},
            },
            {"o.in": "k.held"},
        )
    }
    config = graph_config(make_config, graphs)
    graph = config.graphs["g"]
    assert isinstance(graph, GraphConfig)
    assert graph.nodes["k"] == NodeConfig("k", "input.control", {"control": "fix"}, 10.5, -4.0)
    assert graph.wires == {"o.in": "k.held"}
    assert config.graph.active == "g"


def test_defaults_without_graph_sections(make_config):
    config = make_config()
    assert config.graphs == {} and config.graph.active == "standard"


@pytest.mark.parametrize(
    "graph_id", ["Big", "has space", "x" * 49, ""]
)
def test_graph_ids_are_checked(make_config, graph_id):
    with pytest.raises(ConfigError) as error:
        graph_config(make_config, {graph_id: make_graph({}, {})})
    assert f"graphs.{graph_id}" in str(error.value)


def test_graph_id_standard_is_allowed(make_config):
    config = graph_config(make_config, {"standard": make_graph({}, {})}, standard="on")
    assert "standard" in config.graphs and config.graph.active == "standard"


def test_unknown_graph_key_and_node_without_type(make_config):
    with pytest.raises(ConfigError, match=r"graphs\.g: unbekannte Schlüssel: foo"):
        graph_config(make_config, {"g": {"foo": 1}})
    with pytest.raises(ConfigError, match=r"graphs\.g\.nodes\.n\.type: fehlt"):
        graph_config(make_config, {"g": {"nodes": {"n": {}}}})


def test_two_wires_on_one_input_are_refused(make_config):
    with pytest.raises(ConfigError, match=r"graphs\.g\.wires\.o\.in"):
        graph_config(make_config, {"g": {"wires": {"o.in": ["a.out", "b.out"]}}})


_BAD = [
    ("unknown type", {"n": {"type": "nope"}}, {}, "graphs.g.nodes.n.type"),
    ("unknown param", {"n": _key(color=1)}, {}, "graphs.g.nodes.n.color"),
    ("missing required", {"n": {"type": "input.control"}}, {}, "graphs.g.nodes.n.control"),
    ("unknown control", {"n": _key("nonexistent")}, {}, "graphs.g.nodes.n.control"),
    ("unknown device", {"n": _key(device="ghost")}, {}, "graphs.g.nodes.n.device"),
    (
        "range",
        {"n": {"type": "input.timer", "interval_ms": 10}},
        {},
        "graphs.g.nodes.n.interval_ms",
    ),
    (
        "unknown hardkey",
        {"n": {"type": "ma.hardkey", "hardkey": "NOPE"}},
        {},
        "graphs.g.nodes.n.hardkey",
    ),
    (
        "zero factor",
        {"n": {"type": "route.scale", "factor": 0}},
        {},
        "graphs.g.nodes.n.factor",
    ),
    (
        "device without led protocol",
        {"n": {"type": "led.set", "device": "cherry-g86", "note": 3}, "c": {"type": "input.constant"}},
        {"n.on": "c.out"},
        "graphs.g.nodes.n.device",
    ),
    (
        "required input open",
        {"n": {"type": "ma.hardkey", "hardkey": "FIX"}},
        {},
        "graphs.g.nodes.n",
    ),
    (
        "type mismatch",
        {"k": _key(), "n": {"type": "ma.hardkey", "hardkey": "FIX"}},
        {"n.in": "k.pressed"},
        "graphs.g.wires.n.in",
    ),
    (
        "port does not fit the control",
        {"k": _key(), "n": {"type": "route.scale"}},
        {"n.in": "k.delta"},
        "graphs.g.wires.n.in",
    ),
    (
        "unknown node in wire",
        {"n": {"type": "ma.hardkey", "hardkey": "FIX"}},
        {"n.in": "ghost.out"},
        "graphs.g.wires.n.in",
    ),
    (
        "self wire",
        {"n": {"type": "logic.not"}},
        {"n.in": "n.out"},
        "graphs.g.wires.n.in",
    ),
    (
        "loop without state",
        {"a": {"type": "logic.not"}, "b": {"type": "logic.not"}},
        {"a.in": "b.out", "b.in": "a.out"},
        "graphs.g",
    ),
]


@pytest.mark.parametrize("name,nodes,wires,path", _BAD, ids=[row[0] for row in _BAD])
def test_validation_reports_the_field(make_config, name, nodes, wires, path):
    with pytest.raises(ConfigError) as error:
        graph_config(make_config, {"g": make_graph(nodes, wires)})
    assert error.value.path == path or error.value.path.startswith(path), str(error.value)


def test_loop_error_names_both_nodes(make_config):
    nodes = {"a": {"type": "logic.not"}, "b": {"type": "logic.not"}}
    with pytest.raises(ConfigError, match=r"a, b"):
        graph_config(make_config, {"g": make_graph(nodes, {"a.in": "b.out", "b.in": "a.out"})})


def test_loop_over_a_toggle_is_valid(make_config):
    nodes = {
        "k": _key(),
        "t": {"type": "state.toggle"},
        "n": {"type": "logic.not"},
        "a": {"type": "logic.and"},
        "c": {"type": "input.constant"},
    }
    wires = {"t.toggle": "k.pressed", "n.in": "t.out", "a.in1": "n.out", "a.in2": "c.out"}
    graph_config(make_config, {"g": make_graph(nodes, wires)})
    kinds = {"t": "state", "n": "logic", "a": "logic"}
    plan = build_plan(kinds, {("n", "in"): ("t", "out"), ("t", "set"): ("a", "out"), ("a", "in1"): ("n", "out")})
    assert plan.order == ("t", "n", "a") and plan.delayed == {("t", "set")}


def test_bad_loop_inside_a_state_component_is_refused():
    kinds = {"t": "state", "a": "logic", "b": "logic"}
    wires = {("a", "in"): ("b", "out"), ("b", "in"): ("a", "out"), ("t", "set"): ("a", "out"), ("a", "in2"): ("t", "out")}
    with pytest.raises(LoopError):
        build_plan(kinds, wires)


def test_duplicate_status_names_name_both_nodes(make_config):
    nodes = {
        "c": {"type": "input.constant"},
        "s1": {"type": "status.signal", "name": "mode"},
        "s2": {"type": "status.signal", "name": "mode"},
    }
    wires = {"s1.in": "c.out", "s2.in": "c.out"}
    with pytest.raises(ConfigError, match=r"graphs\.g\.nodes\.s2\.name.*graphs\.g\.nodes\.s1"):
        graph_config(make_config, {"g": make_graph(nodes, wires)})


def test_led_note_collisions_name_both_users(make_config):
    led = {"type": "led.set", "device": "asl-mk2-e4b3", "note": 40}
    nodes = {"c": {"type": "input.constant"}, "l1": led, "l2": dict(led)}
    wires = {"l1.on": "c.out", "l2.on": "c.out"}
    with pytest.raises(ConfigError, match=r"graphs\.g\.nodes\.l2\.note.*graphs\.g\.nodes\.l1"):
        graph_config(make_config, {"g": make_graph(nodes, wires)})


@pytest.mark.parametrize(
    "param,value,message",
    [("color_on", "green", "ganze Zahl"), ("color_on", 128, "höchstens 127"), ("level_off", 1.5, "ganze Zahl"), ("device", 3, "Zeichenkette")],
)
def test_led_params_keep_their_stored_shape(make_config, param, value, message):
    led = {"type": "led.set", "device": "asl-mk2-e4b3", "note": 40, param: value}
    nodes = {"c": {"type": "input.constant"}, "l": led}
    with pytest.raises(ConfigError, match=rf"graphs\.g\.nodes\.l\.{param}.*{message}"):
        graph_config(make_config, {"g": make_graph(nodes, {"l.on": "c.out"})})


def test_led_node_fields_name_their_device():
    params = {spec.path: spec for spec in NODE_TYPES["led.set"].params}
    assert params["device"].type == "device-ref" and params["device"].ref_kind == "led"
    assert {name: params[name].type for name in ("note", "color_on", "level_on")} == {
        "note": "note",
        "color_on": "color-index",
        "level_on": "led-level",
    }
    assert {params[name].led_device for name in ("note", "color_on", "color_off", "level_on", "level_off")} == {"device"}


def test_led_note_taken_by_executor_feedback(make_config):
    """A graph ``led.set`` may share a note with executor feedback."""

    base = make_config()
    from ma2pi.feedback.targets import build_feedback_targets

    targets, _ = build_feedback_targets(base)
    target = targets[0]
    nodes = {
        "c": {"type": "input.constant"},
        "l": {"type": "led.set", "device": target.device, "note": target.note},
    }
    config = graph_config(make_config, {"g": make_graph(nodes, {"l.on": "c.out"})})
    led = config.graphs["g"].nodes["l"]
    assert (led.params["device"], led.params["note"]) == (target.device, target.note)


def test_every_node_type_has_an_evaluation_or_is_passive():
    passive = {"input.control", "input.hardkey", "input.executor", "input.bank", "meta.note"}
    for node_id, node in NODE_TYPES.items():
        assert (node.evaluate is not None) or node_id in passive, node_id


def test_node_param_defaults_validate_themselves():
    for node_id, node in NODE_TYPES.items():
        from ma2pi.graph.params import check_param

        for spec in node.params:
            if spec.default is not None:
                check_param(spec, spec.default, f"{node_id}.{spec.path}")




def test_same_led_note_in_two_graphs_is_valid_when_only_one_is_active(make_config):
    def mutate(data):
        data["led"].update(enabled=True, device="asl-mk2-e4b3")
        data["graph"] = {"active": "a"}

    nodes = {
        "c": {"type": "input.constant"},
        "l": {"type": "led.set", "device": "asl-mk2-e4b3", "note": 9},
    }
    graph = make_graph(nodes, {"l.on": "c.out"})
    config = graph_config(make_config, {"a": graph, "b": graph}, mutate=mutate)
    assert config.graph.active == "a"


def test_unknown_active_graph_is_a_field_error(make_config):
    with pytest.raises(ConfigError, match=r"graph\.active") as error:
        graph_config(make_config, {"g": make_graph({}, {})}, mutate=lambda d: d.__setitem__("graph", {"active": "ghost"}))
    assert error.value.path == "graph.active"


def test_fixed_led_note_is_free_on_an_active_user_graph(make_config):
    def mutate(data):
        data["led"].update(enabled=True, device="asl-mk2-e4b3")

    nodes = {"c": {"type": "input.constant"}, "l": {"type": "led.set", "device": "asl-mk2-e4b3", "note": 9}}
    graph_config(make_config, {"g": make_graph(nodes, {"l.on": "c.out"})}, standard="off", mutate=mutate)


def test_every_port_has_wording_for_people():
    """Ports are shown by label; the id stays for wires and TOML."""

    for node in NODE_TYPES.values():
        for rule in node.ports:
            assert rule.text != rule.name, f"{node.id}.{rule.name} hat keine Bezeichnung"
        for port in node.ports_for({**node.defaults(), "inputs": 3, "outputs": 3}):
            assert port.label and "{n}" not in port.label


def test_port_labels_follow_the_counter_and_the_node():
    select = {p.name: p.label for p in NODE_TYPES["route.select"].ports_for({**NODE_TYPES["route.select"].defaults(), "inputs": 3})}
    assert (select["in1"], select["in3"], select["select"]) == ("Eingang 1", "Eingang 3", "Auswahl")
    led = {p.name: p for p in NODE_TYPES["led.set"].ports_for(NODE_TYPES["led.set"].defaults())}
    assert (led["on"].label, led["color"].label, led["brightness"].label) == ("Leuchtet", "Farbe", "Helligkeit")
    assert "ersetzt" in led["color"].help
