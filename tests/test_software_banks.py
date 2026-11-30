"""Software banks: ``BankState``, the graph nodes and the switch through the pipeline."""

from __future__ import annotations

import asyncio
import contextlib

import pytest

from ma2pi.banks import BankState
from ma2pi.config import ConfigError
from ma2pi.events import DeviceLost, InputEvent
from ma2pi.graph.runtime import GraphRuntime
from ma2pi.graph_bridge import GraphBridge
from ma2pi.mapping import MappingEngine
from ma2pi.pipeline import process_input
from ma2pi.playback import PlaybackRouter

from .graph_helpers import graph_config, key, make_graph, runtime_for
from .test_graph_bridge import Feedback, Sink, _Idle

ENC = "midicraft-enc"
PUSH = "midicraft-push"
CHERRY = "cherry-g86"


def software(*devices, modifier="ma", rows=None, standard="on", extra=None):
    """A mutator: software banks for ``devices`` and U1..U4 selecting banks 1..4."""

    def mutate(data):
        data["mapping"].setdefault("device_banks", {})
        for device in devices:
            data["mapping"]["device_banks"].setdefault(device, {}).update(
                software_banks=True, bank_size=10
            )
        assign = rows
        if assign is None:
            assign = [
                {"control": f"u{n}", "device": devices[0], "bank": n} for n in range(1, 5)
            ]
        data["mapping"]["bank_select"] = {"modifier": modifier, "assign": assign}
        if standard == "on":
            data["graph"] = {"active": "standard"}
        if extra is not None:
            extra(data)

    return mutate


def fader(value=0.5, bank=1, device=ENC, control="mc_fader_1") -> InputEvent:
    return InputEvent("value", control, value, device, bank)


# -- BankState ------------------------------------------------------------------


def test_start_state_is_the_hardware_bank(make_config):
    banks = BankState(make_config(software(ENC)))
    assert (banks.active(ENC), banks.shown(ENC)) == (1, 1)
    assert banks.software(ENC) and not banks.software(CHERRY)
    assert banks.active(CHERRY) is None


def test_hardware_bank_setting_is_the_start_bank(make_config):
    def extra(data):
        data["mapping"]["device_banks"][ENC]["hardware_bank"] = 3

    banks = BankState(make_config(software(ENC, extra=extra)))
    assert (banks.active(ENC), banks.shown(ENC)) == (3, 3)


def test_event_carries_the_active_bank(make_config):
    banks = BankState(make_config(software(ENC)))
    assert banks.set(ENC, 3)
    assert (banks.active(ENC), banks.shown(ENC)) == (3, 1)
    assert banks.retag(fader(bank=1)).bank == 3


def test_device_without_software_banks_is_untouched(make_config):
    banks = BankState(make_config(software(ENC)))
    event = key("fix", 1, device=CHERRY, bank=2)
    assert banks.retag(event) is event


def test_hardware_switch_is_detected(make_config):
    banks = BankState(make_config(software(ENC)))
    banks.set(ENC, 3)
    changes = []
    banks.add_listener(changes.append)
    assert banks.retag(fader(bank=2)).bank == 2
    assert (banks.active(ENC), banks.shown(ENC)) == (2, 2)
    assert [(c.source, c.active, c.shown) for c in changes] == [("hardware", 2, 2)]


def test_software_switch_survives_input_on_the_shown_bank(make_config):
    banks = BankState(make_config(software(ENC)))
    banks.retag(fader(bank=2))  # the device now stands on bank 2
    banks.set(ENC, 3)
    assert banks.retag(fader(bank=2)).bank == 3
    assert (banks.active(ENC), banks.shown(ENC)) == (3, 2)


def test_set_same_or_invalid_bank_changes_nothing(make_config):
    banks = BankState(make_config(software(ENC)))
    changes = []
    banks.add_listener(changes.append)
    assert not banks.set(ENC, 1)
    assert not banks.set(ENC, 99)
    assert not banks.set(CHERRY, 2)
    assert changes == []


def test_listener_sees_previous_values(make_config):
    banks = BankState(make_config(software(ENC)))
    changes = []
    banks.add_listener(changes.append)
    banks.set(ENC, 4)
    change = changes[0]
    assert (change.device, change.active, change.previous_active) == (ENC, 4, 1)
    assert change.active_changed and not change.shown_changed


def test_reload_keeps_a_valid_bank(make_config):
    banks = BankState(make_config(software(ENC)))
    banks.set(ENC, 3)
    banks.set_config(make_config(software(ENC)))
    assert banks.active(ENC) == 3


def test_reload_falls_back_when_the_bank_is_gone(make_config):
    banks = BankState(make_config(software(ENC)))
    banks.set(ENC, 3)

    def two_banks(data):
        data["profiles"][ENC]["banks"] = [
            bank for bank in data["profiles"][ENC]["banks"] if bank["number"] <= 2
        ]

    rows = [{"control": "u1", "device": ENC, "bank": 1}, {"control": "u2", "device": ENC, "bank": 2}]
    banks.set_config(make_config(software(ENC, rows=rows, extra=two_banks)))
    assert (banks.active(ENC), banks.shown(ENC)) == (1, 1)


def test_reload_without_software_banks_forgets_the_device(make_config):
    banks = BankState(make_config(software(ENC)))
    banks.set_config(make_config())
    assert not banks.software(ENC)


def test_reopened_device_shows_the_hardware_bank_again(make_config):
    banks = BankState(make_config(software(ENC)))
    banks.set(ENC, 2)
    banks.retag(fader(bank=2))
    banks.device_reopened(ENC)
    assert (banks.active(ENC), banks.shown(ENC)) == (2, 1)


def test_snapshot(make_config):
    banks = BankState(make_config(software(ENC)))
    banks.set(ENC, 2)
    assert banks.snapshot() == {ENC: {"active": 2, "shown": 1}}


# -- graph nodes ----------------------------------------------------------------


def _graph(make_config, nodes, wires, **kw):
    return graph_config(
        make_config,
        {"g": make_graph(nodes, wires)},
        mutate=software(ENC, standard="off", **kw),
        standard="off",
    )


def test_bank_select_rejects_a_device_without_software_banks(make_config):
    nodes = {"b": {"type": "bank.select", "device": CHERRY, "bank": 2}, "c": {"type": "input.constant", "kind": "bool"}}
    with pytest.raises(ConfigError, match=r"graphs\.g\.nodes\.b\.device"):
        _graph(make_config, {**nodes, "e": {"type": "logic.edge"}}, {"e.in": "c.out", "b.in": "e.rising"})


def test_bank_select_rejects_a_bank_outside_the_profile(make_config):
    def extra(data):
        data["profiles"][ENC]["banks"] = [
            bank for bank in data["profiles"][ENC]["banks"] if bank["number"] <= 2
        ]

    nodes = {
        "b": {"type": "bank.select", "device": ENC, "bank": 5},
        "c": {"type": "input.constant", "kind": "bool"},
        "e": {"type": "logic.edge"},
    }
    rows = [{"control": "u1", "device": ENC, "bank": 1}]
    with pytest.raises(ConfigError, match=r"graphs\.g\.nodes\.b\.bank"):
        _graph(make_config, nodes, {"e.in": "c.out", "b.in": "e.rising"}, rows=rows, extra=extra)


def _calls(sinks):
    """Sink calls without the housekeeping of a load."""

    return [call for call in sinks.take() if call[0] != "release_owners"]


def _bank_runtime(make_config, nodes, wires):
    config = _graph(make_config, nodes, wires)
    banks = BankState(config)
    runtime, sinks = runtime_for(config)
    runtime.banks = banks
    banks.add_listener(runtime.bank_changed)
    runtime.load(config, __import__("ma2pi.graph.validate", fromlist=["x"]).validate_config(config), 0.0)
    return runtime, sinks, banks


def test_bank_select_node_emits_the_effect_on_a_pulse(make_config):
    runtime, sinks, _ = _bank_runtime(
        make_config,
        {"k": {"type": "input.control", "control": "u2"}, "b": {"type": "bank.select", "device": ENC, "bank": 2}},
        {"b.in": "k.pressed"},
    )
    runtime.on_event(key("u2", 1), 0.0)
    runtime.on_event(key("u2", 0), 0.0)
    assert [call[0:1] + call[2:] for call in _calls(sinks)] == [("bank_select", ENC, 2)]


def test_bank_select_node_does_not_fire_at_start(make_config):
    runtime, sinks, _ = _bank_runtime(
        make_config,
        {"k": {"type": "input.control", "control": "u2"}, "b": {"type": "bank.select", "device": ENC, "bank": 2}},
        {"b.in": "k.pressed"},
    )
    assert _calls(sinks) == []


def test_input_bank_follows_the_active_bank(make_config):
    runtime, sinks, banks = _bank_runtime(
        make_config,
        {"b": {"type": "input.bank", "device": ENC}},
        {},
    )
    node = runtime.graphs["g"].by_id["b"]
    assert node.out["bank"] == 1.0 and node.out["changed"] is False
    banks.set(ENC, 3)
    assert node.out["bank"] == 3.0
    # the pulse is a transient of one evaluation
    assert node.out["changed"] is False


def test_input_bank_pulses_into_its_graph(make_config):
    runtime, sinks, banks = _bank_runtime(
        make_config,
        {
            "b": {"type": "input.bank", "device": ENC},
            "c": {"type": "ma.command", "text": "Go"},
        },
        {"c.in": "b.changed"},
    )
    banks.set(ENC, 2)
    assert _calls(sinks) == [("command", "Go")]


def test_input_bank_is_zero_for_a_device_without_software_banks(make_config):
    runtime, _, _ = _bank_runtime(
        make_config,
        {"b": {"type": "input.bank", "device": CHERRY}},
        {},
    )
    assert runtime.graphs["g"].by_id["b"].out["bank"] == 0.0


def test_input_bank_has_no_pulse_after_a_swap(make_config):
    runtime, sinks, banks = _bank_runtime(
        make_config,
        {"b": {"type": "input.bank", "device": ENC}, "c": {"type": "ma.command", "text": "Go"}},
        {"c.in": "b.changed"},
    )
    banks.set(ENC, 2)
    sinks.take()
    from ma2pi.graph.validate import validate_config

    config = _graph(
        make_config,
        {"b": {"type": "input.bank", "device": ENC}, "c": {"type": "ma.command", "text": "Go"}},
        {"c.in": "b.changed"},
    )
    runtime.load(config, validate_config(config), 1.0)
    assert _calls(sinks) == []
    assert runtime.graphs["g"].by_id["b"].out["bank"] == 2.0


# -- the standard switch through the pipeline ------------------------------------


class Setup:
    """Pipeline, engine, playback, graph runtime and bank state as the daemon wires them."""

    def __init__(self, make_config, mutate) -> None:
        self.config = make_config(mutate)
        self.sink = Sink()
        self.engine = MappingEngine(self.config, self.sink)
        self.playback = PlaybackRouter(self.engine, self.sink)
        self.banks = BankState(self.config)
        self.bridge = GraphBridge(self.engine, self.playback, Feedback(), {}, self.banks)
        self.graph = GraphRuntime(self.bridge)
        self.graph.banks = self.banks
        self.banks.add_listener(self.playback.bank_changed)
        self.banks.add_listener(self.graph.bank_changed)
        self.graph.load_config(self.config)
        self.queue: asyncio.Queue = asyncio.Queue()
        self.changes: list = []
        self.banks.add_listener(self.changes.append)

    async def feed(self, *items) -> None:
        for item in items:
            await self.queue.put(item)
        task = asyncio.create_task(
            process_input(
                self.queue,
                self.engine,
                _Idle(),
                None,
                self.playback,
                graph=self.graph,
                banks=self.banks,
            )
        )
        try:
            while not self.queue.empty():
                await asyncio.sleep(0)
            await asyncio.sleep(0.01)
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


async def test_modifier_and_key_switch_the_bank(make_config):
    s = Setup(make_config, software(ENC))
    await s.feed(key("ma", 1), key("u2", 1), key("u2", 0))
    assert s.banks.active(ENC) == 2
    actions = s.sink.take()
    assert ("press", "MA") in actions
    assert not [a for a in actions if a[0] in ("press", "release") and a[1] not in ("MA",)]


async def test_modifier_is_sent_unchanged_to_the_console(make_config):
    s = Setup(make_config, software(ENC))
    await s.feed(key("ma", 1), key("u2", 1), key("u2", 0), key("ma", 0))
    actions = s.sink.take()
    assert actions[0] == ("press", "MA") and actions[-1] == ("release", "MA")


async def test_key_without_modifier_acts_like_before(make_config):
    def extra(data):
        data["mapping"]["keys"]["u1"] = {"hardkey": "SET"}

    s = Setup(make_config, software(ENC, extra=extra))
    await s.feed(key("u1", 1), key("u1", 0))
    assert s.banks.active(ENC) == 1
    assert s.sink.take() == [("press", "SET"), ("release", "SET")]


async def test_release_after_the_modifier_does_not_reach_the_mapping(make_config):
    def extra(data):
        data["mapping"]["keys"]["u2"] = {"hardkey": "SET"}

    s = Setup(make_config, software(ENC, extra=extra))
    await s.feed(key("ma", 1), key("u2", 1), key("ma", 0), key("u2", 0))
    assert s.banks.active(ENC) == 2
    assert ("press", "SET") not in s.sink.take()


async def test_empty_modifier_switches_on_every_press(make_config):
    s = Setup(make_config, software(ENC, modifier=""))
    await s.feed(key("u3", 1), key("u3", 0))
    assert s.banks.active(ENC) == 3
    assert s.sink.take() == []


async def test_one_key_two_devices(make_config):
    rows = [
        {"control": "u2", "device": ENC, "bank": 2},
        {"control": "u2", "device": PUSH, "bank": 2},
    ]
    s = Setup(make_config, software(ENC, PUSH, rows=rows))
    await s.feed(key("ma", 1), key("u2", 1), key("u2", 0))
    assert (s.banks.active(ENC), s.banks.active(PUSH)) == (2, 2)


async def test_playback_follows_the_active_bank(make_config):
    s = Setup(make_config, software(ENC))
    await s.feed(fader(0.25))
    assert s.sink.take()[-1][:3] == ("pb_fader", "current", 1)
    await s.feed(key("ma", 1), key("u2", 1), key("u2", 0), key("ma", 0))
    s.sink.take()
    await s.feed(fader(0.5, bank=1))  # the device still sends on bank 1
    assert s.sink.take()[-1][:3] == ("pb_fader", "current", 11)


async def test_hardware_switch_sets_the_bank(make_config):
    s = Setup(make_config, software(ENC))
    await s.feed(fader(0.5, bank=2))
    assert (s.banks.active(ENC), s.banks.shown(ENC)) == (2, 2)
    assert s.sink.take()[-1][:3] == ("pb_fader", "current", 11)


async def test_graph_control_filter_sees_the_active_bank(make_config):
    def extra(data):
        data["graph"] = {"active": "g"}
        data["graphs"] = {
            "g": make_graph(
                {
                    "k": {"type": "input.control", "control": "mc_fader_1", "device": ENC, "bank": 3},
                    "o": {"type": "ma.command", "text": "Seen"},
                    "e": {"type": "logic.edge"},
                    "c": {"type": "logic.compare", "op": "gt", "threshold": 0.1},
                },
                {"c.in": "k.value", "e.in": "c.out", "o.in": "e.rising"},
            )
        }

    s = Setup(make_config, software(ENC, extra=extra))
    await s.feed(fader(0.5, bank=1))
    assert ("command", "Seen") not in s.sink.take()
    s.banks.set(ENC, 3)
    s.graph.on_event(fader(0.0, bank=3))
    await s.feed(fader(0.5, bank=1))
    assert ("command", "Seen") in s.sink.take()


async def test_release_after_the_switch_goes_to_the_press_bank(make_config):
    s = Setup(make_config, software(ENC))
    button = lambda value, bank=1: InputEvent("key", "mc_click_1", value, ENC, bank)  # noqa: E731
    await s.feed(button(1))
    first = [a for a in s.sink.take() if a[0] == "pb_button"]
    s.banks.set(ENC, 3)
    await s.feed(button(0))
    released = [a for a in s.sink.take() if a[0] == "pb_button"]
    assert first[0][2] == released[0][2] and first[0][4] is True and released[0][4] is False


async def test_device_lost_resets_only_the_shown_bank(make_config):
    s = Setup(make_config, software(ENC))
    await s.feed(fader(0.5, bank=2))
    s.banks.set(ENC, 3)
    await s.feed(DeviceLost(ENC, "unplugged"))
    assert (s.banks.active(ENC), s.banks.shown(ENC)) == (3, 1)


async def test_ma_page_is_sent_once_on_the_switch(make_config):
    def extra(data):
        data["mapping"]["device_banks"][ENC]["2"] = {"ma_page": 4}

    s = Setup(make_config, software(ENC, extra=extra))
    await s.feed(key("ma", 1), key("u2", 1), key("u2", 0), key("ma", 0))
    assert [a for a in s.sink.take() if a[0] == "command"] == [("command", "Page 4")]
    await s.feed(fader(0.5, bank=1))
    assert [a for a in s.sink.take() if a[0] == "command"] == []


async def test_bank_without_ma_page_sends_nothing(make_config):
    s = Setup(make_config, software(ENC))
    await s.feed(key("ma", 1), key("u3", 1), key("u3", 0), key("ma", 0))
    assert [a for a in s.sink.take() if a[0] == "command"] == []


async def test_taking_the_standard_graph_over_keeps_the_switch(make_config):
    from ma2pi.graph.standard import compile_standard
    from ma2pi.web.serialize import serialize_graph

    base = make_config(software(ENC))
    taken = serialize_graph(compile_standard(base))

    def extra(data):
        data["graph"] = {"active": "standard"}
        data["graphs"] = {"standard": taken}

    s = Setup(make_config, software(ENC, standard="off", extra=extra))
    assert "standard_banks" not in s.graph.graphs
    await s.feed(key("ma", 1), key("u2", 1), key("u2", 0))
    assert s.banks.active(ENC) == 2


def test_standard_graph_runs_only_the_bank_part_when_on(make_config):
    from ma2pi.graph.validate import validate_config

    config = make_config(software(ENC))
    assert set(validate_config(config)) == {"standard_banks"}
    assert set(validate_config(make_config())) == set()


# -- Beobachtung ----------------------------------------------------------------


def _client(config):
    from types import SimpleNamespace

    return SimpleNamespace(
        connected=True,
        authenticated=True,
        session=1,
        queue=[],
        limiter=SimpleNamespace(effective_rate=25.0),
        screen_mode=False,
        screen_modifier_held=False,
        screen_encoder_active=False,
        config=config,
        frames_sent=0,
        last_frame_types=[],
        reconnects=0,
        last_error=None,
    )


def test_status_snapshot_lists_software_devices_only(make_config):
    from ma2pi.snapshots import status_snapshot

    config = make_config(software(ENC))
    banks = BankState(config)
    banks.set(ENC, 3)
    snapshot = status_snapshot(_client(config), banks=banks)
    assert snapshot["banks"] == {ENC: {"active": 3, "shown": 1}}


def test_status_snapshot_without_software_banks_is_empty(make_config):
    from ma2pi.snapshots import status_snapshot

    config = make_config()
    assert status_snapshot(_client(config), banks=BankState(config))["banks"] == {}
    assert status_snapshot(_client(config))["banks"] == {}


def test_bank_event_carries_device_and_numbers(make_config):
    from ma2pi.snapshots import bank_event

    banks = BankState(make_config(software(ENC)))
    changes = []
    banks.add_listener(changes.append)
    banks.set(ENC, 2)
    assert bank_event(changes[0]) == {
        "type": "bank",
        "data": {"device": ENC, "active": 2, "shown": 1, "source": "graph"},
    }
