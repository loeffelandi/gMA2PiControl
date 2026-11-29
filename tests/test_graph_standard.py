"""The standard graph does what the built-in implementation does (task 5.2).

Both run the same input script: the built-in one with its hooks (engine, client
mode state, LED output), the graph one with ``standard_scenarios = "off"`` and
the compiled standard graph taken over as an ordinary graph.  They must agree on
the effective encoder mode at every encoder turn, on the LED states, and on the
status signals.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from ma2pi.config import AppConfig
from ma2pi.daemon import _install_modifier_hooks
from ma2pi.graph.runtime import GraphRuntime
from ma2pi.config.catalog import CATALOG
from ma2pi.graph.standard import (
    STANDARD_SETTINGS,
    compile_standard,
    settings_for_nodes,
    standard_notes,
    toggle_sources,
)
from ma2pi.graph.validate import validate_config
from ma2pi.ma2_client import Ma2Client
from ma2pi.mapping import MappingEngine
from ma2pi.web.serialize import serialize_graph

from .graph_helpers import RecordingSinks
from .test_mapping import Sink, encoder, key

ASL = "asl-mk2-e4b3"


class Probe(Sink):
    """Console sink that also records the effective mode of each encoder turn."""

    def __init__(self, mode) -> None:
        super().__init__()
        self._mode = mode
        self.modes: list[str] = []
        self.toggles = 0

    def encoder_slot(self, slot: int, delta: float, screen: bool = False) -> None:
        self.modes.append("screen" if screen or self._mode() else "attribute")

    def toggle_screen_mode(self) -> None:
        self.toggles += 1
        self.toggle()


class BuiltInLed:
    def __init__(self, shown: "Shown") -> None:
        self._shown = shown

    def set_mode_color(self, screen_mode: bool) -> None:
        self._shown.set("mode", screen_mode)

    def set_fine(self, pressed: bool) -> None:
        self._shown.set("fine", pressed)

    def set_nipple(self, pressed: bool) -> None:
        self._shown.set("nipple", pressed)


def _config(make_config, standard: str = "on", graph=None, mutate=None, **led):
    def apply(data):
        data["mapping"]["encoder_acceleration"]["curve"] = "none"
        data["led"].update(enabled=True, device=ASL, **led)
        data["graph"] = {"standard_scenarios": standard}
        if graph is not None:
            data["graphs"] = {"takeover": graph}
        if mutate is not None:
            mutate(data)

    return make_config(apply)


def _collapse(states):
    result = []
    for state in states:
        if not result or result[-1] != state:
            result.append(state)
    return result


class Shown:
    """Current LED states; ``take`` returns what changed since the last call (order free)."""

    def __init__(self) -> None:
        self.now: dict[str, bool] = {}
        self._seen: dict[str, bool] = {}

    def set(self, kind: str, state: bool) -> None:
        self.now[kind] = state

    def take(self) -> frozenset:
        changed = frozenset((k, v) for k, v in self.now.items() if self._seen.get(k) != v)
        self._seen = dict(self.now)
        return changed


def run_builtin(config: AppConfig, script):
    client = Ma2Client(config)
    shown = Shown()
    led = BuiltInLed(shown)
    client.set_led(led)
    sink = Probe(lambda: client.screen_encoder_active)
    sink.toggle = client._toggle_screen_mode
    engine = MappingEngine(config, sink, clock=lambda: 0.0)
    sv = SimpleNamespace(engine=engine, led_holder={"led": led}, client=client)
    _install_modifier_hooks(sv)
    engine.screen_modifier_hook = client.set_screen_modifier
    led.set_mode_color(False)  # LedOutput.apply_mode when the output opens
    led.set_fine(False)
    led.set_nipple(False)
    changes = [shown.take()]
    signals = []
    for event in script:
        engine.handle(event, now=0.0)
        if event.kind == "encoder":
            engine.flush_all(0.05)
        changes.append(shown.take())
        signals.append((client.screen_mode, client.screen_modifier_held, client.screen_encoder_active))
    return sink.modes, changes, signals


def run_graph(config: AppConfig, script):
    sinks = RecordingSinks()
    runtime = GraphRuntime(sinks, clock=lambda: 0.0)
    runtime.load(config, validate_config(config), 0.0)
    probe = Probe(lambda: False)
    engine = MappingEngine(config, probe, clock=lambda: 0.0)
    engine.screen_provider = lambda: bool(runtime.signals.get("screen_encoder_active", False))
    shown = Shown()
    _show(config, shown, sinks.take())
    changes = [shown.take()]
    signals = []
    for event in script:
        if not runtime.on_event(event, 0.0):
            engine.handle(event, now=0.0)
        if event.kind == "encoder":
            engine.flush_all(0.05)
        signals.append(
            tuple(bool(runtime.signals.get(name, False))
                  for name in ("screen_mode", "screen_modifier_held", "screen_encoder_active"))
        )
        _show(config, shown, sinks.take())
        changes.append(shown.take())
    return probe.modes, changes, signals


def _show(config: AppConfig, shown: "Shown", calls) -> None:
    led = config.led
    for call in calls:
        if call[0] != "led":
            continue
        _, _owner, _device, note, color, level = call
        if note == led.note:
            shown.set("mode", color == led.screen_color)
        elif note == led.fine_note:
            shown.set("fine", level == led.fine_pressed_brightness)
        elif note == led.nipple_note:
            shown.set("nipple", level == led.nipple_pressed_brightness)


def _takeover(make_config, **led):
    standard = _config(make_config, **led)
    graph = serialize_graph(compile_standard(standard))
    return standard, _config(make_config, standard="off", graph=graph, **led)


SCRIPT = [
    key("ma", 1), encoder(1, 1), key("ma", 0), encoder(1, 1),
    key("asl_bank", 1, "asl"), key("asl_bank", 0, "asl"), encoder(1, 1),
    key("ma", 1), encoder(1, 1), key("ma", 0), encoder(1, 1),
    key("asl_button_2", 1, "asl"), key("asl_button_2", 0, "asl"),
    key("asl_button_3", 1, "asl"), key("asl_button_3", 0, "asl"),
    key("asl_bank", 1, "asl"), key("asl_bank", 0, "asl"), encoder(1, 1),
]

VARIANTS = {
    "defaults": {},
    "fine_named": {"fine_control": "asl_click_1"},
    "nipple_named": {"nipple_control": "fix"},
    "bindings_off": {"fine_control": "none", "nipple_control": "none"},
}


@pytest.mark.parametrize("variant", sorted(VARIANTS))
def test_standard_graph_matches_the_builtin_implementation(make_config, variant):
    builtin_config, graph_config = _takeover(make_config, **VARIANTS[variant])
    script = SCRIPT + [key("asl_click_1", 1, "asl"), key("asl_click_1", 0, "asl"), key("fix", 1), key("fix", 0)]
    assert run_graph(graph_config, script) == run_builtin(builtin_config, script)


def test_the_graph_shows_both_modes_and_leds(make_config):
    """Guard against two empty runs agreeing: the script really changes mode and LEDs."""

    _, graph_config = _takeover(make_config)
    modes, changes, signals = run_graph(graph_config, SCRIPT)
    assert set(modes) == {"screen", "attribute"}
    assert {kind for change in changes for kind, _ in change} == {"mode", "fine", "nipple"}
    assert (True, False, True) in signals and (False, True, True) in signals


def test_momentary_binding_to_another_control_matches(make_config):
    def momentary(data):
        data["mapping"].setdefault("screen_mode", {})["momentary"] = "asl_button_3"

    on = _config(make_config, mutate=momentary)
    graph = serialize_graph(compile_standard(on))
    off = _config(make_config, standard="off", graph=graph, mutate=momentary)
    script = [key("ma", 1), encoder(1, 1), key("ma", 0), key("asl_button_3", 1, "asl"), encoder(1, 1),
              key("asl_button_3", 0, "asl"), encoder(1, 1)]
    assert run_graph(off, script) == run_builtin(on, script)


def test_graph_without_led_output_still_publishes_the_signals(make_config):
    config = _config(make_config, mutate=lambda data: data["led"].update(enabled=False))
    graph = compile_standard(config)
    types = {node.type for node in graph.nodes.values()}
    assert "led.set" not in types and "status.signal" in types
    assert settings_for_nodes(graph.nodes) == {}


def test_standard_settings_cover_every_live_led_field():
    """Every non-deprecated field of led.mode / led.fine / led.nipple maps to exactly one node."""

    by_path = {spec.path: spec for spec in CATALOG}
    claimed: dict[str, str] = {}
    for nid, paths in STANDARD_SETTINGS.items():
        for path in paths:
            assert path in by_path, path
            assert not by_path[path].deprecated, path
            assert path not in claimed, f"{path} already on {claimed[path]}"
            claimed[path] = nid
    for group in ("led.mode", "led.fine", "led.nipple"):
        for spec in CATALOG:
            if spec.group != group or spec.deprecated:
                continue
            assert spec.path in claimed, f"{spec.path} has no LED node (add it to STANDARD_SETTINGS)"


def _banked(make_config, base_keys, layer_keys):
    def mutate(data):
        data["profiles"]["bank-test"] = {
            "controls": [{"id": "bt_button", "kind": "button"}, {"id": "bt_other", "kind": "button"}],
            "banks": [
                {"number": 1, "notes": {"55": "bt_button", "56": "bt_other"}},
                {"number": 2, "notes": {"55": "bt_button", "56": "bt_other"}},
            ],
        }
        data["devices"]["banktest"] = {
            "backend": "midi", "vendor_id": 0x04D8, "product_id": 0x1234,
            "name_contains": "Bank Test", "profile": "bank-test",
        }
        data["mapping"]["keys"].update(base_keys)
        data["mapping"]["device_banks"] = {"banktest": {"2": {"keys": layer_keys}}}

    return make_config(mutate)


def test_toggle_keys_follow_the_mapping_including_bank_layers(make_config):
    config = _banked(make_config, {}, {"bt_other": {"screen_mode": True}})
    assert ("asl_bank", "", 0) in toggle_sources(config)
    assert ("bt_other", "banktest", 2) in toggle_sources(config)
    nodes = compile_standard(config).nodes
    banked = [n for n in nodes.values() if n.params.get("control") == "bt_other"]
    assert banked and banked[0].params["bank"] == 2 and banked[0].params["device"] == "banktest"


def test_a_layer_that_overrides_a_toggle_key_is_reported(make_config):
    config = _banked(make_config, {"bt_button": {"screen_mode": True}}, {"bt_button": {"hardkey": "FIX"}})
    notes = standard_notes(config)
    assert notes and "bt_button" in notes[0] and "Bank 2" in notes[0]


def test_standard_graph_is_valid_and_not_run_while_it_is_on(make_config):
    config = _config(make_config)
    compiled = validate_config(config)
    assert "standard" not in compiled  # the built-in implementation works while it is "on"


def test_standard_graph_of_the_example_configuration_is_the_golden_one():
    import json
    import os
    from pathlib import Path

    from ma2pi.config import load_config

    root = Path(__file__).resolve().parent.parent
    golden = Path(__file__).resolve().parent / "golden" / "standard_graph.json"
    current = json.loads(json.dumps(serialize_graph(compile_standard(load_config(root / "config.toml")))))
    if os.environ.get("UPDATE_GOLDEN") == "1":
        golden.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    assert current == json.loads(golden.read_text(encoding="utf-8")), (
        "Standard-Graph geändert: mit UPDATE_GOLDEN=1 pytest tests/test_graph_standard.py neu erzeugen"
    )


def test_status_modes_come_from_the_client_while_the_standard_is_on(make_config):
    from ma2pi.snapshots import status_snapshot

    config = _config(make_config)
    client = Ma2Client(config)
    client._toggle_screen_mode()
    runtime = GraphRuntime(RecordingSinks())
    snap = status_snapshot(client, graph=runtime)
    assert (snap["screen_mode"], snap["screen_encoder_active"]) == (True, True)
    assert snap["signals"]["screen_mode"] is True


def test_status_modes_come_from_the_graph_signals_when_it_is_off(make_config):
    from ma2pi.snapshots import status_snapshot

    standard, config = _takeover(make_config)
    client = Ma2Client(config)
    runtime = GraphRuntime(RecordingSinks(), clock=lambda: 0.0)
    runtime.load(config, validate_config(config), 0.0)
    assert status_snapshot(client, graph=runtime)["screen_encoder_active"] is False
    runtime.on_event(key("ma", 1), 0.0)
    snap = status_snapshot(client, graph=runtime)
    assert (snap["screen_mode"], snap["screen_modifier_held"], snap["screen_encoder_active"]) == (False, True, True)
    runtime.connection_lost(0.0)
    assert status_snapshot(client, graph=runtime)["screen_modifier_held"] is False  # loss lets go
    assert snap["graphs"]["takeover"]["active"] is True


def test_no_graph_publishes_the_mode_when_the_standard_is_off_and_no_graph_exists(make_config):
    from ma2pi.snapshots import status_snapshot

    config = _config(make_config, standard="off")
    snap = status_snapshot(Ma2Client(config), graph=GraphRuntime(RecordingSinks()))
    assert (snap["screen_mode"], snap["screen_modifier_held"], snap["screen_encoder_active"]) == (False, False, False)
    assert snap["signals"] == {}
