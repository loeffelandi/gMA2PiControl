"""Configuration of software banks, bank selection and the bank indicator."""

from __future__ import annotations

import logging

import pytest

from ma2pi.config import ConfigError

ENC = "midicraft-enc"


def _enc(software=True, **extra):
    def mutate(data):
        table = data["mapping"].setdefault("device_banks", {}).setdefault(ENC, {})
        table["software_banks"] = software
        table.update(extra)

    return mutate


def _select(rows, modifier="ma", software=True):
    def mutate(data):
        _enc(software)(data)
        data["mapping"]["bank_select"] = {"modifier": modifier, "assign": rows}

    return mutate


def _row(control="u1", device=ENC, bank=1):
    return {"control": control, "device": device, "bank": bank}


def test_valid_software_banks(make_config):
    config = make_config(_enc(True, hardware_bank=1))
    settings = config.mapping.device_banks[ENC]
    assert settings.software_banks is True
    assert settings.hardware_bank == 1


def test_software_banks_default_off(make_config):
    config = make_config()
    assert not config.mapping.device_banks.get(ENC) or not config.mapping.device_banks[ENC].software_banks


def test_software_banks_need_a_profile_with_banks(make_config):
    def mutate(data):
        data["mapping"].setdefault("device_banks", {})["cherry-g86"] = {"software_banks": True}

    with pytest.raises(ConfigError, match="software_banks"):
        make_config(mutate)


def test_hardware_bank_must_exist_in_the_profile(make_config):
    with pytest.raises(ConfigError, match="hardware_bank"):
        make_config(_enc(True, hardware_bank=99))


def test_valid_bank_select(make_config):
    config = make_config(_select([_row("u1", bank=1), _row("u2", bank=2)]))
    select = config.mapping.bank_select
    assert select.modifier == "ma"
    assert [(r.control, r.device, r.bank) for r in select.assign] == [
        ("u1", ENC, 1),
        ("u2", ENC, 2),
    ]


def test_bank_select_device_without_software_banks(make_config):
    with pytest.raises(ConfigError, match=r"bank_select\.assign\[0\]\.device"):
        make_config(_select([_row()], software=False))


def test_bank_select_duplicate_row(make_config):
    with pytest.raises(ConfigError, match=r"bank_select\.assign\[1\].*assign\[0\]"):
        make_config(_select([_row("u1", bank=1), _row("u1", bank=2)]))


def test_bank_select_modifier_as_control(make_config):
    with pytest.raises(ConfigError, match=r"assign\[0\]\.control"):
        make_config(_select([_row("ma")]))


def test_bank_select_unknown_modifier(make_config):
    with pytest.raises(ConfigError, match=r"bank_select\.modifier"):
        make_config(_select([_row()], modifier="gibt-es-nicht"))


def test_bank_select_unknown_control_and_bank(make_config):
    with pytest.raises(ConfigError, match=r"assign\[0\]\.control"):
        make_config(_select([_row("gibt-es-nicht")]))
    with pytest.raises(ConfigError, match=r"assign\[0\]\.bank"):
        make_config(_select([_row(bank=99)]))


def test_bank_select_empty_modifier(make_config):
    config = make_config(_select([_row()], modifier=""))
    assert config.mapping.bank_select.modifier == ""


def test_bank_indicator_defaults(config):
    assert config.feedback.bank_indicator_ms == 2000
    assert config.feedback.bank_indicator_color == "magenta"


def test_bank_indicator_invalid_color(make_config):
    with pytest.raises(ConfigError, match=r"feedback\.bank_indicator_color"):
        make_config(lambda d: d["feedback"].__setitem__("bank_indicator_color", "foo"))


def test_bank_indicator_invalid_duration(make_config):
    with pytest.raises(ConfigError, match=r"feedback\.bank_indicator_ms"):
        make_config(lambda d: d["feedback"].__setitem__("bank_indicator_ms", 20000))


def test_refresh_interval_is_read_but_warns(make_config, caplog):
    def mutate(data):
        data["profiles"][ENC]["led_feedback"]["refresh_interval_ms"] = 1500

    with caplog.at_level(logging.WARNING):
        config = make_config(mutate)
    warnings = [r for r in caplog.records if "refresh_interval_ms" in r.getMessage()]
    assert len(warnings) == 1
    assert config.profiles[ENC].led_feedback.refresh_interval_ms == 1500


def test_refresh_interval_range_is_still_checked(make_config):
    def mutate(data):
        data["profiles"][ENC]["led_feedback"]["refresh_interval_ms"] = 50

    with pytest.raises(ConfigError, match="refresh_interval_ms"):
        make_config(mutate)


def test_refresh_interval_is_not_serialized(make_config):
    from ma2pi.web.serialize import redacted_config

    def mutate(data):
        data["profiles"][ENC]["led_feedback"]["refresh_interval_ms"] = 1500

    payload = redacted_config(make_config(mutate))
    assert "refresh_interval_ms" not in payload["profiles"][ENC]["led_feedback"]


def test_saving_a_profile_drops_the_deprecated_key():
    from ma2pi.config_store.banks import drop_deprecated_profile_keys

    patch = {"profiles": {ENC: {"led_feedback": {"frame_interval_ms": 25}}, "other": {}}}
    out = drop_deprecated_profile_keys(patch)
    assert out["profiles"][ENC]["led_feedback"] == {
        "frame_interval_ms": 25,
        "refresh_interval_ms": None,
    }
    assert out["profiles"]["other"] == {}


def test_catalog_marks_refresh_deprecated():
    from ma2pi.config.catalog import CATALOG

    spec = next(s for s in CATALOG if s.path.endswith("led_feedback.refresh_interval_ms"))
    assert spec.deprecated
    paths = {s.path for s in CATALOG}
    assert {"feedback.bank_indicator_ms", "feedback.bank_indicator_color"} <= paths
