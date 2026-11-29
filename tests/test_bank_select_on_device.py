"""Bank selection at the device itself: Nipple as modifier, column keys, held indicator."""

from __future__ import annotations

from ma2pi.config import find_config
from ma2pi.config.bindings import resolved_bindings
from ma2pi.graph.standard import compile_standard

from .conftest import CONFIG_PATH
from .graph_helpers import key
from .test_software_banks import CHERRY, ENC, Setup, software

ASL = "asl-mk2-e4b3"
NIPPLE = "asl_button_3"


def _columns(extra=None):
    """Rows of the shipped switch: U1..U4 plus the three button rows by column."""

    rows = [{"control": f"u{n}", "device": ENC, "bank": n} for n in range(1, 5)]
    for row in (1, 2, 3):
        rows += [{"control": f"mc_row{row}_{n}", "device": ENC, "bank": n} for n in range(1, 6)]

    def mutate(data):
        data["mapping"]["keys"].pop(NIPPLE, None)
        data["mapping"].setdefault("modifiers", {})[NIPPLE] = {"hardkey": "NIPPLE"}
        if extra is not None:
            extra(data)

    return rows, mutate


def _setup(make_config, extra=None) -> Setup:
    rows, nipple = _columns(extra)
    return Setup(make_config, _compose(software(ENC, modifier=NIPPLE, rows=rows), nipple))


def _compose(first, second):
    def mutate(data):
        second(data)
        first(data)

    return mutate


def _feedback(setup: Setup):
    return setup.bridge._feedback


# -- shipped configuration ------------------------------------------------------


def test_shipped_config_uses_nipple_as_the_bank_modifier():
    config = find_config(CONFIG_PATH)
    select = config.mapping.bank_select
    assert select.modifier == NIPPLE
    assert config.mapping.modifiers[NIPPLE].hardkey == "NIPPLE"
    assert NIPPLE not in config.mapping.keys
    assert resolved_bindings(config)["nipple"] == NIPPLE


def test_shipped_config_selects_by_column_and_by_u_keys():
    config = find_config(CONFIG_PATH)
    rows = {(row.control, row.device): row.bank for row in config.mapping.bank_select.assign}
    assert [rows[(f"u{n}", ENC)] for n in range(1, 5)] == [1, 2, 3, 4]
    for row in (1, 2, 3):
        assert [rows[(f"mc_row{row}_{n}", ENC)] for n in range(1, 6)] == [1, 2, 3, 4, 5]
    assert len(rows) == 19


# -- selecting with the keys of the device --------------------------------------


async def test_column_key_with_the_modifier_selects_the_bank(make_config):
    s = _setup(make_config)
    await s.feed(
        key(NIPPLE, 1, device=ASL),
        key("mc_row3_2", 1, device=ENC),
        key("mc_row3_2", 0, device=ENC),
    )
    assert s.banks.active(ENC) == 2
    actions = s.sink.take()
    assert not [a for a in actions if a[0] == "pb_button"]
    assert ("press", "NIPPLE") in actions


async def test_column_key_without_the_modifier_is_a_normal_button(make_config):
    s = _setup(make_config)
    await s.feed(key("mc_row3_2", 1, device=ENC), key("mc_row3_2", 0, device=ENC))
    assert s.banks.active(ENC) == 1
    presses = [a for a in s.sink.take() if a[0] == "pb_button"]
    assert [a[-1] for a in presses] == [True, False]


async def test_fast_taps_keep_every_press_and_release(make_config):
    s = _setup(make_config)
    events = []
    for _ in range(5):
        events += [key("mc_row3_1", 1, device=ENC), key("mc_row3_1", 0, device=ENC)]
    await s.feed(*events)
    presses = [a[-1] for a in s.sink.take() if a[0] == "pb_button"]
    assert presses == [True, False] * 5


async def test_u_keys_select_with_the_nipple_too(make_config):
    s = _setup(make_config)
    await s.feed(key(NIPPLE, 1, device=ASL), key("u3", 1, device=CHERRY), key("u3", 0, device=CHERRY))
    assert s.banks.active(ENC) == 3


async def test_every_control_with_the_nipple_hardkey_is_the_modifier(make_config):
    """The Cherry key that sends NIPPLE (here ``target``) holds the modifier like the ASL button."""

    def cherry_nipple(data):
        data["mapping"]["keys"]["target"] = {"hardkey": "NIPPLE"}

    s = _setup(make_config, cherry_nipple)
    await s.feed(key("target", 1, device=CHERRY))
    assert [(device, held) for _, device, held in _feedback(s).holds] == [(ENC, True)]
    await s.feed(key("mc_row1_4", 1, device=ENC), key("mc_row1_4", 0, device=ENC))
    assert s.banks.active(ENC) == 4
    await s.feed(key("target", 0, device=CHERRY))
    assert [held for _, _, held in _feedback(s).holds] == [True, False]


async def test_ma_no_longer_switches(make_config):
    s = _setup(make_config)
    await s.feed(key("ma", 1), key("u2", 1), key("u2", 0), key("ma", 0))
    assert s.banks.active(ENC) == 1


async def test_nipple_alone_is_still_the_nipple_key(make_config):
    s = _setup(make_config)
    await s.feed(key(NIPPLE, 1, device=ASL), key(NIPPLE, 0, device=ASL))
    actions = s.sink.take()
    # as a modifier the hardkey is held at once (press, press with hold), then released
    assert actions[0] == ("press", "NIPPLE") and actions[-1] == ("release", "NIPPLE")
    assert {name for _, name in actions} == {"NIPPLE"}


# -- the held indicator ----------------------------------------------------------


async def test_the_indicator_is_held_while_the_modifier_is_down(make_config):
    s = _setup(make_config)
    await s.feed(key(NIPPLE, 1, device=ASL))
    holds = _feedback(s).holds
    assert [(device, held) for _, device, held in holds] == [(ENC, True)]
    await s.feed(key(NIPPLE, 0, device=ASL))
    assert [(device, held) for _, device, held in holds] == [(ENC, True), (ENC, False)]


async def test_releasing_before_the_column_key_still_ends_the_indicator(make_config):
    s = _setup(make_config)
    await s.feed(
        key(NIPPLE, 1, device=ASL),
        key("mc_row1_4", 1, device=ENC),
        key(NIPPLE, 0, device=ASL),
        key("mc_row1_4", 0, device=ENC),
    )
    assert s.banks.active(ENC) == 4
    assert [held for _, _, held in _feedback(s).holds] == [True, False]


async def test_a_graph_swap_releases_the_holders(make_config):
    s = _setup(make_config)
    await s.feed(key(NIPPLE, 1, device=ASL))
    s.graph.release_all()
    assert _feedback(s).released
    assert all(prefix.startswith("graph:") for prefix in _feedback(s).released)


# -- the standard graph -----------------------------------------------------------


def _indicators(graph):
    return {n.id: n.params["device"] for n in graph.nodes.values() if n.type == "bank.indicator"}


def test_standard_graph_holds_the_indicator_per_device(make_config):
    rows, nipple = _columns()
    rows += [{"control": "u1", "device": "midicraft-push", "bank": 1}]

    def mutate(data):
        nipple(data)
        software(ENC, "midicraft-push", modifier=NIPPLE, rows=rows)(data)

    graph = compile_standard(make_config(mutate))
    assert sorted(_indicators(graph).values()) == [ENC, "midicraft-push"]
    wires = {target: source for target, source in graph.wires.items() if target.endswith(".in")}
    for node in _indicators(graph):
        assert wires[f"{node}.in"] == "bank_modifier.held"


def test_standard_graph_without_a_modifier_has_no_indicator(make_config):
    graph = compile_standard(make_config(software(ENC, modifier="")))
    assert _indicators(graph) == {}


# -- the node ---------------------------------------------------------------------


def _node_runtime(make_config, device=ENC):
    from ma2pi.banks import BankState
    from ma2pi.graph.validate import validate_config

    from .test_software_banks import _graph
    from .graph_helpers import runtime_for

    config = _graph(
        make_config,
        {"k": {"type": "input.control", "control": "u2"}, "b": {"type": "bank.indicator", "device": device}},
        {"b.in": "k.held"},
    )
    runtime, sinks = runtime_for(config)
    runtime.banks = BankState(config)
    runtime.load(config, validate_config(config), 0.0)
    return runtime, sinks


def _indicator_calls(sinks):
    return [call for call in sinks.take() if call[0].startswith("bank_indicator")]


def test_node_rejects_a_device_without_software_banks(make_config):
    import pytest

    from ma2pi.config import ConfigError

    with pytest.raises(ConfigError, match=r"graphs\.g\.nodes\.b\.device"):
        _node_runtime(make_config, device=CHERRY)


def test_node_holds_while_the_input_is_true(make_config):
    runtime, sinks = _node_runtime(make_config)
    assert _indicator_calls(sinks) == []  # nothing at start
    runtime.on_event(key("u2", 1), 0.0)
    runtime.on_event(key("u2", 0), 0.1)
    held = [(call[2], call[3]) for call in _indicator_calls(sinks)]
    assert held == [(ENC, True), (ENC, False)]


def test_node_lets_go_when_the_session_is_lost(make_config):
    runtime, sinks = _node_runtime(make_config)
    runtime.on_event(key("u2", 1), 0.0)
    sinks.take()
    runtime.connection_lost(0.2)
    calls = _indicator_calls(sinks)
    # local only (``!``): the console session is gone, but the LEDs return to normal
    assert [(call[0], call[2], call[3]) for call in calls] == [("bank_indicator!", ENC, False)]
