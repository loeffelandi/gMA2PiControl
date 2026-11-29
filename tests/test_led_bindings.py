"""Fine and Nipple LED follow ``led.fine_control`` and ``led.nipple_control``."""

from __future__ import annotations

from types import SimpleNamespace

from ma2pi.daemon import _install_modifier_hooks
from ma2pi.mapping import MappingEngine

from .test_mapping import Sink, key


class FakeLed:
    def __init__(self) -> None:
        self.calls: list[tuple[str, bool]] = []

    def set_fine(self, pressed: bool) -> None:
        self.calls.append(("fine", pressed))

    def set_nipple(self, pressed: bool) -> None:
        self.calls.append(("nipple", pressed))


def _wired(make_config, **led):
    config = make_config(lambda data: data["led"].update(led))
    engine = MappingEngine(config, Sink(), clock=lambda: 0.0)
    fake = FakeLed()
    sv = SimpleNamespace(
        engine=engine,
        led_holder={"led": fake},
        client=SimpleNamespace(set_screen_modifier=lambda held: None),
    )
    _install_modifier_hooks(sv)
    return engine, fake, sv


def test_auto_binds_cycle_modifier_to_fine_and_nipple_hardkey_to_nipple(make_config):
    engine, led, _ = _wired(make_config)
    engine.handle(key("asl_button_2", 1, "asl"))
    engine.handle(key("asl_button_2", 0, "asl"))
    engine.handle(key("asl_button_3", 1, "asl"))
    engine.handle(key("asl_button_3", 0, "asl"))
    assert led.calls == [
        ("fine", True),
        ("fine", False),
        ("nipple", True),
        ("nipple", False),
    ]


def test_unbound_controls_do_not_touch_the_leds(make_config):
    engine, led, _ = _wired(make_config)
    engine.handle(key("fix", 1))
    engine.handle(key("fix", 0))
    assert led.calls == []


def test_named_fine_control_drives_the_fine_led(make_config):
    engine, led, _ = _wired(make_config, fine_control="asl_click_1")
    engine.handle(key("asl_button_2", 1, "asl"))
    assert led.calls == []  # the cycle modifier no longer lights it
    engine.handle(key("asl_click_1", 1, "asl"))
    engine.handle(key("asl_click_1", 0, "asl"))
    assert led.calls == [("fine", True), ("fine", False)]


def test_named_nipple_control_works_without_the_nipple_hardkey(make_config):
    engine, led, _ = _wired(make_config, nipple_control="fix")
    engine.handle(key("asl_button_3", 1, "asl"))
    assert led.calls == []
    engine.handle(key("fix", 1))
    engine.handle(key("fix", 0))
    assert led.calls == [("nipple", True), ("nipple", False)]


def test_disabled_bindings_keep_both_leds_idle(make_config):
    engine, led, _ = _wired(make_config, fine_control="none", nipple_control="none")
    for control in ("asl_button_2", "asl_button_3"):
        engine.handle(key(control, 1, "asl"))
        engine.handle(key(control, 0, "asl"))
    assert led.calls == []


def test_led_stays_lit_until_the_last_bound_control_is_released(make_config):
    """Two controls on the NIPPLE hardkey count as one binding under ``auto``."""

    config = make_config(
        lambda data: data["mapping"]["keys"].update(asl_bank={"hardkey": "NIPPLE"})
    )
    engine = MappingEngine(config, Sink(), clock=lambda: 0.0)
    led = FakeLed()
    sv = SimpleNamespace(
        engine=engine, led_holder={"led": led}, client=SimpleNamespace(set_screen_modifier=lambda held: None)
    )
    _install_modifier_hooks(sv)
    engine.handle(key("asl_button_3", 1, "asl"))
    engine.handle(key("asl_bank", 1, "asl"))
    engine.handle(key("asl_button_3", 0, "asl"))
    assert led.calls[-1] == ("nipple", True)
    engine.handle(key("asl_bank", 0, "asl"))
    assert led.calls[-1] == ("nipple", False)


def test_config_swap_uses_the_new_binding(make_config):
    engine, led, _ = _wired(make_config)
    engine.cleanup()
    engine.swap_config(make_config(lambda data: data["led"].update(fine_control="none")))
    engine.handle(key("asl_button_2", 1, "asl"))
    assert led.calls == []


def test_missing_led_output_is_ignored(make_config):
    engine, led, sv = _wired(make_config)
    sv.led_holder.clear()
    engine.handle(key("asl_button_2", 1, "asl"))
    assert led.calls == []
