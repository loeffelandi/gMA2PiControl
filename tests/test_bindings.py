"""Control bindings ``auto | <control> | none`` (``config/bindings.py``)."""

from __future__ import annotations

import pytest

from ma2pi.config import ConfigError
from ma2pi.config.bindings import (
    FINE,
    MOMENTARY,
    NIPPLE,
    configured_ref,
    resolve_control_ref,
    resolve_control_refs,
    resolved_bindings,
)

_SETTERS = {
    MOMENTARY: lambda data, value: data["mapping"].setdefault("screen_mode", {}).update(momentary=value),
    FINE: lambda data, value: data["led"].update(fine_control=value),
    NIPPLE: lambda data, value: data["led"].update(nipple_control=value),
}
_PATHS = {
    MOMENTARY: "mapping.screen_mode.momentary",
    FINE: "led.fine_control",
    NIPPLE: "led.nipple_control",
}


def test_defaults_are_auto(make_config):
    config = make_config()
    assert [configured_ref(config, kind) for kind in (MOMENTARY, FINE, NIPPLE)] == ["auto"] * 3


def test_auto_reproduces_the_former_hardcoded_controls(config):
    """MA for the momentary modifier, ``cycle_modifier`` for Fine, NIPPLE for the LED."""

    assert resolved_bindings(config) == {
        MOMENTARY: "ma",
        FINE: config.mapping.resolution.cycle_modifier,
        NIPPLE: "asl_button_3",
    }
    assert config.mapping.resolution.cycle_modifier == "asl_button_2"


def test_auto_without_an_ma_control_gives_no_momentary_mode(make_config):
    config = make_config(lambda data: data["mapping"]["modifiers"]["ma"].update(hardkey="FIX"))
    assert resolve_control_ref(config, "auto", MOMENTARY) is None
    assert resolve_control_refs(config, "auto", MOMENTARY) == ()


def test_auto_without_cycle_modifier_gives_no_fine_binding(make_config):
    config = make_config(
        lambda data: data["mapping"]["encoder_resolution"]["modifiers"].pop("cycle")
    )
    assert resolve_control_ref(config, "auto", FINE) is None


def test_auto_finds_every_control_that_sends_the_hardkey(make_config):
    """Several controls on MA all count, as before the binding existed."""

    config = make_config(
        lambda data: data["mapping"]["keys"].update(asl_bank={"hardkey": "MA"})
    )
    assert resolve_control_refs(config, "auto", MOMENTARY) == ("ma", "asl_bank")
    assert resolve_control_ref(config, "auto", MOMENTARY) == "ma"


@pytest.mark.parametrize("kind", [MOMENTARY, FINE, NIPPLE])
def test_named_control_is_used_as_given(make_config, kind):
    config = make_config(lambda data: _SETTERS[kind](data, "asl_click_1"))
    assert configured_ref(config, kind) == "asl_click_1"
    assert resolve_control_ref(config, "asl_click_1", kind) == "asl_click_1"


@pytest.mark.parametrize("kind", [MOMENTARY, FINE, NIPPLE])
def test_none_turns_the_function_off(make_config, kind):
    config = make_config(lambda data: _SETTERS[kind](data, "none"))
    assert resolve_control_ref(config, "none", kind) is None
    assert resolve_control_refs(config, "none", kind) == ()


@pytest.mark.parametrize("kind", [MOMENTARY, FINE, NIPPLE])
def test_unknown_control_names_the_field_and_the_control(make_config, kind):
    with pytest.raises(ConfigError) as info:
        make_config(lambda data: _SETTERS[kind](data, "gibt_es_nicht"))
    assert info.value.path == _PATHS[kind]
    assert "gibt_es_nicht" in info.value.detail


@pytest.mark.parametrize("kind", [MOMENTARY, FINE, NIPPLE])
def test_binding_must_be_a_string(make_config, kind):
    with pytest.raises(ConfigError) as info:
        make_config(lambda data: _SETTERS[kind](data, 5))
    assert info.value.path == _PATHS[kind]


def test_screen_mode_table_rejects_unknown_keys(make_config):
    with pytest.raises(ConfigError, match="unbekannte Schlüssel: x"):
        make_config(lambda data: data["mapping"].__setitem__("screen_mode", {"x": 1}))
