"""Characterisation tests for the config parser (change ``modularize-backend-packages``).

Splitting ``ma2pi.config`` into a package must not change what the parser
accepts, what it reports first, or the canonical form handed to the UI:

* ``tests/golden/config_redacted.json`` is ``redacted_config()`` of the example
  ``config.toml``,
* ``tests/golden/config_errors.json`` maps a named mutation of that file to the
  first ``ConfigError`` (path and message).  The multi-fault cases pin down the
  order in which sections are checked.

Regenerate both after an intended change with
``UPDATE_GOLDEN=1 pytest tests/test_config_golden.py``.
"""

from __future__ import annotations

import copy
import json
import os
import tomllib
from pathlib import Path
from typing import Any, Callable

import pytest

from ma2pi.config import ConfigError, load_config, parse_config
from ma2pi.web.serialize import redacted_config

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = Path(__file__).resolve().parent / "golden"
UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"

Mutation = Callable[[dict[str, Any]], None]


def _profile(data: dict, name: str = "midicraft-enc") -> dict:
    return data["profiles"][name]


def _first_playback(data: dict) -> dict:
    return next(iter(data["mapping"]["playbacks"].values()))


MUTATIONS: dict[str, Mutation] = {
    "top.unknown_key": lambda d: d.__setitem__("extra", 1),
    "top.schema_version": lambda d: d.__setitem__("schema_version", 3),
    "ma2.unknown_key": lambda d: d["ma2"].__setitem__("nope", True),
    "ma2.port_range": lambda d: d["ma2"].__setitem__("port", 0),
    "ma2.keepalive": lambda d: d["ma2"].__setitem__("keepalive_interval", 10.0),
    "ma2.two_passwords": lambda d: d["ma2"].__setitem__("password_env", "X"),
    "ma2.no_password": lambda d: d["ma2"].pop("password_file"),
    "ma2.transport": lambda d: d["ma2"].__setitem__("hardkey_transport", "carrier-pigeon"),
    "reconnect.delay": lambda d: d["reconnect"].__setitem__("initial_delay", -1),
    "rate_limit.rate": lambda d: d["rate_limit"].__setitem__("messages_per_second", 0),
    "logging.level": lambda d: d["logging"].__setitem__("level", "LOUD"),
    "web.port": lambda d: d["web"].__setitem__("port", 70000),
    "web.pin": lambda d: d["web"].__setitem__("pin", "12"),
    "mcp.token": lambda d: d.setdefault("mcp", {}).__setitem__("token", "short"),
    "mcp.unknown_key": lambda d: d.setdefault("mcp", {}).__setitem__("nope", True),
    "screen_helper.port": lambda d: d["screen_helper"].__setitem__("port", 0),
    "midi_remote.channels": lambda d: d["midi_remote"].__setitem__("channels", [17]),
    "midi_remote.sync": lambda d: d["midi_remote"].__setitem__("sync", "sometimes"),
    "power.hold_controls": lambda d: d["power"].__setitem__("hold_controls", ["nope", "off"]),
    "power.presses": lambda d: d["power"].__setitem__("confirm_presses", 0),
    "led.device": lambda d: d["led"].__setitem__("device", "ghost"),
    "led.note": lambda d: d["led"].__setitem__("note", 300),
    "led.color": lambda d: d["led"].__setitem__("attribute_color", "chartreuse"),
    "feedback.interval": lambda d: d["feedback"].__setitem__("interval_ms", 1),
    "hardkeys.missing_code": lambda d: d["hardkeys"].pop("MA"),
    "hardkeys.bad_code": lambda d: d["hardkeys"].__setitem__("MA", -5),
    "devices.unknown_profile": lambda d: d["devices"]["midicraft-enc"].__setitem__(
        "profile", "ghost"
    ),
    "devices.unknown_key": lambda d: d["devices"]["midicraft-enc"].__setitem__("nope", 1),
    "devices.backend": lambda d: d["devices"]["midicraft-enc"].__setitem__("backend", "carrier"),
    "profiles.duplicate_control": lambda d: _profile(d)["controls"].append(
        copy.deepcopy(_profile(d)["controls"][0])
    ),
    "profiles.control_kind": lambda d: _profile(d)["controls"][0].__setitem__("kind", "knob"),
    "profiles.note_unknown_control": lambda d: _profile(d)["banks"][0]["notes"].__setitem__(
        "55", "ghost"
    ),
    "profiles.note_range": lambda d: _profile(d)["banks"][0]["notes"].__setitem__(
        "200", "mc_click_1"
    ),
    "profiles.bank_duplicate": lambda d: _profile(d)["banks"].append(
        copy.deepcopy(_profile(d)["banks"][0])
    ),
    "profiles.bank_channel": lambda d: _profile(d)["banks"][0].__setitem__("channel", 17),
    "profiles.led_protocol": lambda d: _profile(d)["led_feedback"].__setitem__(
        "protocol", "midicraft-v9"
    ),
    "profiles.midi_encoder_duplicate": lambda d: d["profiles"]["asl-mk2-e4b3"][
        "midi_encoders"
    ].append(copy.deepcopy(d["profiles"]["asl-mk2-e4b3"]["midi_encoders"][0])),
    "mapping.unknown_key": lambda d: d["mapping"].__setitem__("nope", 1),
    "mapping.key_hardkey": lambda d: d["mapping"]["keys"]["num_1"].__setitem__("hardkey", "NOPE"),
    "mapping.key_unknown_control": lambda d: d["mapping"]["keys"].__setitem__(
        "ghost", {"hardkey": "MA"}
    ),
    "mapping.modifier": lambda d: d["mapping"]["modifiers"]["ma"].__setitem__("hardkey", "NOPE"),
    "mapping.encoder_duplicate": lambda d: d["mapping"]["encoders"].append(
        copy.deepcopy(d["mapping"]["encoders"][0])
    ),
    "mapping.encoder_slot": lambda d: d["mapping"]["encoders"][0].__setitem__("slot", 99),
    "mapping.screen_encoder": lambda d: d["mapping"]["screen_encoders"].__setitem__("1", 99),
    "mapping.playback_unknown_control": lambda d: d["mapping"]["playbacks"].__setitem__(
        "ghost", {"page": "current", "executor": 1, "kind": "fader"}
    ),
    "mapping.playback_executor": lambda d: _first_playback(d).__setitem__("executor", 0),
    "mapping.playback_page": lambda d: _first_playback(d).__setitem__("page", "nowhere"),
    "mapping.playback_kind": lambda d: _first_playback(d).__setitem__("kind", "slider"),
    "mapping.playback_midi_without_remote": lambda d: (
        d["midi_remote"].__setitem__("enabled", False),
        d["mapping"]["playbacks"]["mc_click_1"].__setitem__("transport", "midi"),
    ),
    "mapping.encoder_acceleration": lambda d: d["mapping"]["encoder_acceleration"].__setitem__(
        "curve", "wobbly"
    ),
    "mapping.value_acceleration": lambda d: d["mapping"]["value_acceleration"].__setitem__(
        "max_multiplier", -1
    ),
    "mapping.resolution": lambda d: d["mapping"]["encoder_resolution"].__setitem__(
        "attribute", {"Pan": "x"}
    ),
    "mapping.device_banks_unknown_device": lambda d: d["mapping"].__setitem__(
        "device_banks", {"ghost": {"bank_size": 5}}
    ),
    "mapping.device_banks_bank_size": lambda d: d["mapping"].__setitem__(
        "device_banks", {"midicraft-enc": {"bank_size": 0}}
    ),
    "layouts.unknown_control": lambda d: d["layouts"]["midicraft-enc"]["rows"][0]["cells"][
        0
    ].__setitem__("control", "ghost"),
    "layouts.unknown_key": lambda d: d["layouts"]["cherry-g86"].__setitem__("nope", 1),
    # Several faults at once: the section checked first is the one reported.
    "order.ma2_before_profiles": lambda d: (
        d["ma2"].__setitem__("port", 0),
        _profile(d)["controls"][0].__setitem__("kind", "knob"),
    ),
    "order.profiles_before_mapping": lambda d: (
        _profile(d)["controls"][0].__setitem__("kind", "knob"),
        _first_playback(d).__setitem__("executor", 0),
    ),
    "order.devices_before_profiles": lambda d: (
        d["devices"]["midicraft-enc"].__setitem__("profile", "ghost"),
        _profile(d)["controls"][0].__setitem__("kind", "knob"),
    ),
    "order.led_before_mapping": lambda d: (
        d["led"].__setitem__("note", 300),
        _first_playback(d).__setitem__("executor", 0),
    ),
    "order.profile_controls_before_notes": lambda d: (
        _profile(d)["banks"][0]["notes"].__setitem__("55", "ghost"),
        _profile(d)["controls"][0].__setitem__("kind", "knob"),
    ),
    "order.mapping_keys_before_playbacks": lambda d: (
        d["mapping"]["keys"].__setitem__("ghost", {"hardkey": "MA"}),
        _first_playback(d).__setitem__("executor", 0),
    ),
    "order.cross_check_midi_address": lambda d: (
        d["midi_remote"].__setitem__("channels", [1]),
        d["mapping"]["playbacks"]["mc_click_1"].__setitem__("transport", "midi"),
    ),
}


def _raw() -> dict[str, Any]:
    from .conftest import load_raw_config

    return load_raw_config()


def _outcome(name: str) -> dict[str, str | None]:
    data = _raw()
    MUTATIONS[name](data)
    try:
        parse_config(data, source_path="<golden>")
    except ConfigError as exc:
        return {"path": exc.path, "message": str(exc)}
    return {"path": None, "message": None}


def _read(name: str) -> Any:
    return json.loads((GOLDEN / name).read_text())


def _write(name: str, value: Any) -> None:
    GOLDEN.mkdir(exist_ok=True)
    (GOLDEN / name).write_text(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n")


def test_redacted_config_matches_golden() -> None:
    current = json.loads(json.dumps(redacted_config(load_config(ROOT / "config.toml"))))
    if UPDATE:
        _write("config_redacted.json", current)
    assert current == _read("config_redacted.json")


def test_error_table_matches_golden() -> None:
    current = {name: _outcome(name) for name in MUTATIONS}
    if UPDATE:
        _write("config_errors.json", current)
    golden = _read("config_errors.json")
    assert set(current) == set(golden), "mutation table and golden file are out of sync"
    mismatches = {name: (golden[name], current[name]) for name in current if current[name] != golden[name]}
    assert not mismatches, f"parser output changed: {mismatches}"


def test_most_mutations_are_actually_rejected() -> None:
    """A mutation that no longer fails would silently weaken the table."""

    accepted = [name for name in MUTATIONS if _outcome(name)["path"] is None]
    assert accepted == [], f"mutations that the parser accepts: {accepted}"
