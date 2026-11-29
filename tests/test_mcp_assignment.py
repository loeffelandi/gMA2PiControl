"""Python assignment model of the MCP mapping tools against the shared fixtures.

``assignment_patches.json`` is also run by ``web/src/lib/assignment.test.ts``;
``assignment_golden.json`` ties the resolution to the daemon runtime.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from ma2pi.config_store.patch import merge_patch
from ma2pi.mcp.assignment import (
    AssignmentError,
    ControlRef,
    Scope,
    bank_offset,
    build_assign_patch,
    build_delete_patch,
    encoder_id_for_control,
    has_entry_in,
    raw_global_executor,
    ref_from,
    resolve_assignment,
    scope_from,
    validate_assignment,
)

FIXTURES = Path(__file__).parent / "fixtures"
PATCHES = json.loads((FIXTURES / "assignment_patches.json").read_text(encoding="utf-8"))
GOLDEN = json.loads((FIXTURES / "assignment_golden.json").read_text(encoding="utf-8"))
DEVICE = PATCHES["device"]


def _ref(case: dict[str, Any]) -> ControlRef:
    return ref_from({**case["ref"], "device": DEVICE})


def _resolved(config: dict, scope: Scope, ref: ControlRef) -> dict[str, Any]:
    result = resolve_assignment(config, scope, ref)
    return {key: result[key] for key in ("assignment", "source", "offset", "conflict")}


def _after(case: dict, patch: dict, expected: dict) -> None:
    config = copy.deepcopy(case["config"])
    merge_patch(config, patch)
    scope = scope_from(expected["scope"]) if "scope" in expected else scope_from(case["scope"])
    got = resolve_assignment(config, scope, _ref(case))
    assert got["assignment"] == expected["assignment"]
    assert got["source"] == expected["source"]
    assert got["offset"] == expected["offset"]


def _cases(key: str) -> list[Any]:
    return [pytest.param(case, id=case["name"]) for case in PATCHES["cases"] if key in case]


@pytest.mark.parametrize("case", _cases("resolve"))
def test_resolution_matches_fixture(case):
    got = _resolved(case["config"], scope_from(case["scope"]), _ref(case))
    assert got == case["resolve"]


@pytest.mark.parametrize("case", _cases("assign"))
def test_assign_patch_matches_fixture(case):
    spec = case["assign"]
    override = spec.get("replace_override_in")
    replace = None if override is None else Scope.in_bank(override["device"], override["bank"])
    config = copy.deepcopy(case["config"])
    if "error" in spec:
        with pytest.raises(AssignmentError) as raised:
            build_assign_patch(config, scope_from(case["scope"]), _ref(case), spec["assignment"], replace)
        assert raised.value.field == spec["error"]["field"]
        return
    patch = build_assign_patch(config, scope_from(case["scope"]), _ref(case), spec["assignment"], replace)
    assert patch == spec["patch"]
    assert config == case["config"], "the config is not mutated"
    if "after" in spec:
        _after(case, patch, spec["after"])


@pytest.mark.parametrize("case", _cases("clear"))
def test_clear_patch_matches_fixture(case):
    spec = case["clear"]
    config = copy.deepcopy(case["config"])
    patch = build_delete_patch(config, scope_from(case["scope"]), _ref(case))
    assert patch == spec["patch"]
    assert config == case["config"]
    if "after" in spec:
        _after(case, patch, spec["after"])


@pytest.mark.parametrize(
    "case", [c for c in _cases("assign") if "error" not in c.values[0]["assign"]]
)
def test_assigning_none_is_clearing(case):
    scope, ref = scope_from(case["scope"]), _ref(case)
    assert build_assign_patch(case["config"], scope, ref, {"kind": "none"}) == build_delete_patch(
        case["config"], scope, ref
    )


@pytest.mark.parametrize(
    "entry", [pytest.param(entry, id=entry["name"]) for entry in PATCHES["validation"]]
)
def test_validation_matches_fixture(entry):
    error = validate_assignment(entry["assignment"])
    assert (error.field if error else None) == entry["field"]


def _kind_of(control: str) -> str:
    if "fader" in control:
        return "fader"
    if "encoder" in control:
        return "encoder"
    return "button"


@pytest.mark.parametrize("case", [pytest.param(c, id=c["name"]) for c in GOLDEN["cases"]])
def test_resolution_matches_the_daemon_golden(case):
    config = {
        "mapping": case["mapping"],
        "midi_remote": {"enabled": case.get("midi_remote_enabled", False)},
    }
    for query in case["queries"]:
        scope = Scope.in_bank(GOLDEN["device"], query["bank"])
        ref = ControlRef(
            GOLDEN["device"], query["control"], _kind_of(query["control"]), None, GOLDEN["bank_size"]
        )
        resolved = resolve_assignment(config, scope, ref)
        if "playback" in query:
            playback = resolved["layers"]["playback"]
            expected = query["playback"]
            if expected is None:
                assert playback is None
                continue
            assert playback is not None
            got = playback["assignment"]
            assert got["page"] == expected["page"]
            assert got["executor"] == expected["executor"]
            assert got["target"] == expected["kind"]
            assert got["accelerated"] == expected["accelerated"]
            transport = got["transport"] or (
                "midi" if expected["kind"] == "button" and case.get("midi_remote_enabled") else "web"
            )
            assert transport == expected["transport"]
            if expected["kind"] == "button":
                assert got["button"] == expected["button"]
        if "key" in query:
            key = resolved["layers"]["key"]["assignment"]
            flat = {
                name: key[field]
                for name, field in (
                    ("hardkey", "hardkey"),
                    ("command", "command"),
                    ("screen", "screen"),
                    ("encoder_press", "encoderPress"),
                )
                if key.get(field) is not None
            }
            assert flat == query["key"]


class TestHelpers:
    def test_has_entry_in(self):
        config = {
            "mapping": {
                "keys": {"btn_a": {"hardkey": "X"}},
                "encoders": [{"id": 1, "slot": 1}],
                "device_banks": {DEVICE: {"2": {"playbacks": {"btn_b": {"executor": 2}}}}},
            }
        }
        btn = lambda name: ControlRef(DEVICE, name, "button", None, 5)  # noqa: E731
        enc = ControlRef(DEVICE, "enc_1", "relative-encoder", 1, 5)
        assert has_entry_in(config, Scope.global_(), btn("btn_a"))
        assert not has_entry_in(config, Scope.global_(), btn("btn_b"))
        assert has_entry_in(config, Scope.in_bank(DEVICE, 2), btn("btn_b"))
        assert not has_entry_in(config, Scope.in_bank(DEVICE, 3), btn("btn_b"))
        assert has_entry_in(config, Scope.global_(), enc)
        assert not has_entry_in(config, Scope.in_bank(DEVICE, 2), enc)

    def test_bank_offset(self):
        config = {"mapping": {"device_banks": {DEVICE: {"2": {"ma_page": 4}}}}}
        assert bank_offset(config, DEVICE, 1, 5) == 0
        assert bank_offset(config, DEVICE, 2, 5) == 0  # MA page of the bank
        assert bank_offset(config, DEVICE, 3, 5) == 10
        assert bank_offset({"mapping": {}}, DEVICE, 3, 5) == 0  # no bank settings

    def test_raw_global_executor(self):
        assert raw_global_executor(11, 10) == 1
        with pytest.raises(AssignmentError) as raised:
            raw_global_executor(10, 10)
        assert raised.value.field == "executor"

    def test_encoder_id_from_inventory_profile_and_naming(self):
        inventory = [{"id": "knob", "kind": "relative-encoder", "encoder_id": 3}]
        profile = [{"id": "dial", "kind": "relative-encoder", "encoder_id": 4}]
        assert encoder_id_for_control("knob", inventory, profile) == 3
        assert encoder_id_for_control("dial", inventory, profile) == 4
        assert encoder_id_for_control("encoder.7") == 7
        assert encoder_id_for_control("encoder.0") is None
        assert encoder_id_for_control("fader_1", inventory, profile) is None

    def test_encoder_lists_as_mapping_normalise_like_arrays(self):
        config = {"mapping": {"encoders": {"1": {"slot": 2}, "2": {"attribute": "Pan"}}}}
        ref = ControlRef(DEVICE, "enc_2", "relative-encoder", 2, 5)
        got = resolve_assignment(config, Scope.global_(), ref)
        assert got["assignment"]["attribute"] == "Pan"
