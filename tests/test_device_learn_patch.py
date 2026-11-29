"""``build_bank_patch``: the config patch a finished device learn session writes."""

from __future__ import annotations

import pytest

from ma2pi.device_learn import (
    DeviceLearnConflict,
    DeviceLearnError,
    DeviceLearnStale,
    build_bank_patch,
)


@pytest.fixture
def banked(make_config):
    def mutate(data):
        data["led"]["enabled"] = False
        data["profiles"]["bank-test"] = {
            "controls": [
                {"id": "bt_fader", "kind": "fader"},
                {"id": "bt_button", "kind": "button"},
            ],
            "banks": [
                {"number": 1, "notes": {"70": "bt_fader", "55": "bt_button"}},
                {"number": 2, "notes": {"12": "bt_button"}},
            ],
        }
        data["devices"]["banktest"] = {
            "backend": "midi",
            "vendor_id": 0x04D8,
            "product_id": 0x1234,
            "name_contains": "Bank Test",
            "profile": "bank-test",
        }

    return make_config(mutate)


def test_new_notes_are_added_and_other_banks_stay(banked) -> None:
    name, patch = build_bank_patch(banked, "banktest", 2, {15: "bt_fader"})

    assert name == "bank-test"
    banks = patch["profiles"]["bank-test"]["banks"]
    assert banks[0] == {
        "number": 1,
        "channel": 1,
        "notes": {"70": "bt_fader", "55": "bt_button"},
    }
    assert banks[1] == {
        "number": 2,
        "channel": 2,
        "notes": {"12": "bt_button", "15": "bt_fader"},
    }


def test_relearning_a_control_replaces_its_old_note(banked) -> None:
    _, patch = build_bank_patch(banked, "banktest", 1, {72: "bt_fader"})

    assert patch["profiles"]["bank-test"]["banks"][0]["notes"] == {
        "55": "bt_button",
        "72": "bt_fader",
    }


def test_note_bound_to_another_control_is_a_conflict(banked) -> None:
    with pytest.raises(DeviceLearnConflict, match="Note 70 ist inzwischen bt_fader"):
        build_bank_patch(banked, "banktest", 1, {70: "bt_button"})


def test_unknown_device_is_stale(banked) -> None:
    with pytest.raises(DeviceLearnStale, match="'gone' ist nicht mehr konfiguriert"):
        build_bank_patch(banked, "gone", 1, {70: "bt_fader"})


def test_errors_are_device_learn_errors() -> None:
    assert issubclass(DeviceLearnStale, DeviceLearnError)
    assert issubclass(DeviceLearnConflict, DeviceLearnError)
