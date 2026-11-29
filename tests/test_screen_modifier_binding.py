"""``mapping.screen_mode.momentary`` drives the engine instead of a hard-coded MA."""

from __future__ import annotations

import pytest

from ma2pi.mapping import MappingEngine

from .test_mapping import Sink, encoder, key


def _config(make_config, momentary: str | None = None):
    def mutate(data):
        data["mapping"]["encoder_acceleration"]["curve"] = "none"
        if momentary is not None:
            data["mapping"].setdefault("screen_mode", {})["momentary"] = momentary

    return make_config(mutate)


def _engine(make_config, momentary: str | None = None):
    sink = Sink()
    engine = MappingEngine(_config(make_config, momentary), sink, clock=lambda: 0.0)
    calls: list[bool] = []
    engine.screen_modifier_hook = calls.append
    return engine, sink, calls


def _turn_slot_one(engine: MappingEngine, sink: Sink) -> tuple:
    sink.actions.clear()
    engine.handle(encoder(1, 1), now=0.0)
    engine.flush_all(0.05)
    return next(action for action in sink.actions if action[0] in {"slot", "screen_slot"})


def test_auto_keeps_ma_as_the_momentary_modifier(make_config):
    engine, sink, calls = _engine(make_config)
    engine.handle(key("ma", 1))
    assert calls == [True]
    assert _turn_slot_one(engine, sink)[0] == "screen_slot"
    engine.handle(key("ma", 0))
    assert calls == [True, False]
    assert _turn_slot_one(engine, sink)[0] == "slot"


def test_named_normal_key_is_the_momentary_modifier(make_config):
    """A control that is an ordinary key (here NIPPLE) works, and MA no longer does."""

    engine, sink, calls = _engine(make_config, "asl_button_3")
    engine.handle(key("ma", 1))
    assert calls == []
    assert _turn_slot_one(engine, sink)[0] == "slot"
    engine.handle(key("ma", 0))

    engine.handle(key("asl_button_3", 1, "asl"))
    assert calls == [True]
    assert _turn_slot_one(engine, sink)[0] == "screen_slot"
    engine.handle(key("asl_button_3", 0, "asl"))
    assert calls == [True, False]


def test_named_local_modifier_is_the_momentary_modifier(make_config):
    engine, sink, calls = _engine(make_config, "asl_button_2")
    engine.handle(key("asl_button_2", 1, "asl"))
    assert calls == [True]
    engine.handle(key("asl_button_2", 0, "asl"))
    assert calls == [True, False]


def test_none_turns_the_momentary_mode_off(make_config):
    engine, sink, calls = _engine(make_config, "none")
    engine.handle(key("ma", 1))
    assert calls == []
    assert _turn_slot_one(engine, sink)[0] == "slot"


def test_cleanup_releases_the_momentary_mode(make_config):
    engine, sink, calls = _engine(make_config, "asl_button_3")
    engine.handle(key("asl_button_3", 1, "asl"))
    engine.cleanup()
    assert calls == [True, False]


def test_release_device_releases_the_momentary_mode(make_config):
    engine, sink, calls = _engine(make_config)
    engine.handle(key("ma", 1, "cherry"))
    engine.release_device("cherry")
    assert calls == [True, False]


def test_second_device_keeps_the_mode_until_the_last_release(make_config):
    engine, sink, calls = _engine(make_config)
    engine.handle(key("ma", 1, "cherry"))
    engine.handle(key("ma", 1, "other"))
    engine.handle(key("ma", 0, "cherry"))
    assert calls == [True]
    engine.handle(key("ma", 0, "other"))
    assert calls == [True, False]


def test_config_swap_resolves_the_new_binding(make_config):
    engine, sink, calls = _engine(make_config)
    engine.handle(key("ma", 1))
    engine.cleanup()  # the apply path releases everything before the swap
    engine.swap_config(_config(make_config, "none"))
    engine.handle(key("ma", 1))
    assert calls == [True, False]
    assert _turn_slot_one(engine, sink)[0] == "slot"
    engine.swap_config(_config(make_config, "asl_button_3"))
    engine.handle(key("asl_button_3", 1, "asl"))
    assert calls == [True, False, True]


@pytest.mark.parametrize("control", ["fix", "asl_button_2"])
def test_control_hook_reports_every_control_once(make_config, control):
    engine, sink, _ = _engine(make_config)
    events: list[tuple[str, bool]] = []
    engine.control_hook = lambda name, held: events.append((name, held))
    engine.handle(key(control, 1, "a"))
    engine.handle(key(control, 1, "b"))
    engine.handle(key(control, 0, "a"))
    assert events == [(control, True)]
    engine.handle(key(control, 0, "b"))
    assert events == [(control, True), (control, False)]


def test_control_hook_reports_cleanup_and_survives_a_failing_hook(make_config):
    engine, sink, _ = _engine(make_config)
    events: list[tuple[str, bool]] = []
    engine.control_hook = lambda name, held: events.append((name, held))
    engine.handle(key("asl_button_3", 1, "asl"))
    engine.cleanup()
    assert events == [("asl_button_3", True), ("asl_button_3", False)]

    def broken(name: str, held: bool) -> None:
        raise RuntimeError("LED kaputt")

    engine.control_hook = broken
    engine.handle(key("fix", 1))
    engine.handle(key("fix", 0))
    assert [a[0] for a in sink.actions if a[0] in {"press", "release"}][-2:] == ["press", "release"]
