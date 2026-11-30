"""Activating a scenario replaces occupancy and runtime state."""

from __future__ import annotations

import copy

from ma2pi.banks import BankState
from ma2pi.config import ConfigError, load_config
from ma2pi.config_store import apply_patch
from ma2pi.events import InputEvent
from ma2pi.graph.runtime import GraphRuntime
from ma2pi.mapping import MappingEngine
from ma2pi.playback import PlaybackRouter
from ma2pi.runtime import ConfigStore, StaleConfig

from .conftest import NullSink
from .graph_helpers import RecordingSinks, key
from .test_graph_nodes import out
from .test_scenario_fileset import _fileset, _show_file, _validate

ENC = "midicraft-enc"

TOGGLE = {
    "title": "Toggle",
    "nodes": {
        "k": {"type": "input.control", "control": "fix"},
        "t": {"type": "state.toggle"},
    },
    "wires": {"t.toggle": "k.pressed"},
}


class ButtonClient:
    def __init__(self) -> None:
        self.buttons: list[tuple] = []

    def playback_button(self, page, executor, button, pressed) -> None:
        self.buttons.append((page, executor, button, pressed))

    def playback_fader(self, page, executor, value) -> None:
        pass

    def press(self, keyname: str, hold: bool = False) -> None:
        pass

    def release(self, keyname: str) -> None:
        pass


def _with_toggle_and_show(tmp_path, raw_config, *, clear_show_playbacks=False):
    show = _show_file(raw_config)
    show["graphs"] = {"g": copy.deepcopy(TOGGLE)}
    if clear_show_playbacks:
        show["mapping"]["playbacks"] = {}
    paths = _fileset(tmp_path, raw_config, {"show.toml": show})
    apply_patch(
        paths,
        {"graphs": {"g": copy.deepcopy(TOGGLE)}},
        owner=None,
        validate=_validate(paths),
    )
    return paths


def _store(paths, *, playback=None, graph=None, banks=None, engine=None, sink=None):
    config = load_config(paths.config)
    sink = sink if sink is not None else NullSink()
    engine = engine if engine is not None else MappingEngine(config, sink)
    store = ConfigStore(config, engine, paths, owner=None)
    if playback is not None:
        store.set_playback(playback)
    if graph is not None:
        graph.load_config(config)
        store.set_graph(graph)
    if banks is not None:
        store.set_banks(banks)
        banks.set_config(config)
    return store, engine, config


async def test_switch_releases_a_held_executor_button(tmp_path, raw_config):
    paths = _with_toggle_and_show(tmp_path, raw_config, clear_show_playbacks=True)
    apply_patch(
        paths,
        {
            "mapping": {
                "playbacks": {
                    "fix": {
                        "page": 1,
                        "executor": 3,
                        "kind": "button",
                        "button": 1,
                        "transport": "web",
                    }
                }
            }
        },
        owner=None,
        validate=_validate(paths),
    )
    client = ButtonClient()
    config = load_config(paths.config)
    engine = MappingEngine(config, client)
    playback = PlaybackRouter(engine, client)
    store = ConfigStore(config, engine, paths, owner=None)
    store.set_playback(playback)

    assert playback.handle(InputEvent("key", "fix", 1, "cherry-g86")) is True
    assert client.buttons == [(1, 3, 1, True)]

    await store.apply({"scenario": {"active": "show"}})

    assert client.buttons[-1] == (1, 3, 1, False)
    assert store.config.scenario.active == "show"
    assert playback.handle(InputEvent("key", "fix", 1, "cherry-g86")) is False


async def test_switch_resets_modifiers_and_graph_state(tmp_path, raw_config):
    paths = _with_toggle_and_show(tmp_path, raw_config)
    sink = NullSink()
    graph = GraphRuntime(RecordingSinks(), clock=lambda: 0.0)
    store, engine, _ = _store(paths, graph=graph, sink=sink)

    engine.handle(InputEvent("key", "ma", 1, "cherry-g86"))
    assert engine.held
    graph.on_event(key("fix", 1), 0.0)
    graph.on_event(key("fix", 0), 0.0)
    assert out(graph, "t", "out") is True

    await store.apply({"scenario": {"active": "show"}})

    assert engine.held == {}
    assert store.config.scenario.active == "show"
    assert out(graph, "t", "out") is False
    assert graph.register == {}


async def test_same_scenario_apply_keeps_graph_toggle(tmp_path, raw_config):
    paths = _with_toggle_and_show(tmp_path, raw_config)
    graph = GraphRuntime(RecordingSinks(), clock=lambda: 0.0)
    store, _, _ = _store(paths, graph=graph)
    graph.on_event(key("fix", 1), 0.0)
    graph.on_event(key("fix", 0), 0.0)
    assert out(graph, "t", "out") is True

    await store.apply({"logging": {"level": "DEBUG"}})

    assert out(graph, "t", "out") is True
    assert store.config.scenario.active == "standard"


async def test_failed_switch_leaves_active_and_runtime(tmp_path, raw_config):
    paths = _with_toggle_and_show(tmp_path, raw_config)
    graph = GraphRuntime(RecordingSinks(), clock=lambda: 0.0)
    store, engine, _ = _store(paths, graph=graph)
    engine.handle(InputEvent("key", "ma", 1, "cherry-g86"))
    graph.on_event(key("fix", 1), 0.0)
    graph.on_event(key("fix", 0), 0.0)
    active = store.config
    generation = store.generation

    try:
        await store.apply({"scenario": {"active": "gibtsnicht"}})
    except ConfigError as caught:
        assert caught.path == "scenario.active"
    else:
        raise AssertionError("unbekanntes Szenario muss abgelehnt werden")

    assert store.config is active
    assert store.config.scenario.active == "standard"
    assert store.generation == generation
    assert engine.held
    assert out(graph, "t", "out") is True


async def test_concurrent_switch_with_same_generation_is_stale(tmp_path, raw_config):
    paths = _with_toggle_and_show(tmp_path, raw_config)
    store, _, _ = _store(paths)
    await store.apply({"scenario": {"active": "show"}}, expected_generation=0)
    assert store.generation == 1
    try:
        await store.apply({"scenario": {"active": "standard"}}, expected_generation=0)
    except StaleConfig as caught:
        assert caught.current == 1
    else:
        raise AssertionError("veraltete Generation muss abgelehnt werden")
    assert store.config.scenario.active == "show"
    assert store.generation == 1


async def test_switch_keeps_a_bank_that_exists_in_the_new_scenario(tmp_path, raw_config):
    show = _show_file(raw_config)
    show["mapping"].setdefault("device_banks", {})["midicraft-enc"] = {
        "software_banks": True,
        "bank_size": 10,
    }
    paths = _fileset(tmp_path, raw_config, {"show.toml": show})
    apply_patch(
        paths,
        {
            "mapping": {
                "device_banks": {"midicraft-enc": {"software_banks": True, "bank_size": 10}}
            }
        },
        owner=None,
        validate=_validate(paths),
    )
    banks = BankState()
    store, _, _ = _store(paths, banks=banks)
    banks.set(ENC, 5)
    assert banks.active(ENC) == 5

    await store.apply({"scenario": {"active": "show"}})

    assert banks.active(ENC) == 5
    assert store.config.scenario.active == "show"


async def test_switch_falls_back_to_bank_1_when_the_bank_is_gone(tmp_path, raw_config):
    show = _show_file(raw_config)
    show["mapping"].setdefault("device_banks", {})["midicraft-enc"] = {
        "software_banks": True,
        "bank_size": 10,
    }
    paths = _fileset(tmp_path, raw_config, {"show.toml": show})
    apply_patch(
        paths,
        {
            "mapping": {
                "device_banks": {"midicraft-enc": {"software_banks": True, "bank_size": 10}}
            }
        },
        owner=None,
        validate=_validate(paths),
    )
    banks = BankState()
    store, _, _ = _store(paths, banks=banks)
    banks.set(ENC, 5)

    payload = []
    for bank in store.config.profiles[ENC].banks:
        if bank.number <= 4:
            payload.append(
                {
                    "number": bank.number,
                    "channel": bank.channel,
                    "notes": dict(bank.notes),
                }
            )
    await store.apply(
        {
            "scenario": {"active": "show"},
            "profiles": {ENC: {"banks": payload}},
        }
    )

    assert store.config.scenario.active == "show"
    assert banks.active(ENC) == 1
    assert banks.shown(ENC) == 1
