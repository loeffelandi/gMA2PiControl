"""Structure of the field catalog (ADR-0029): paths, types, defaults, bounds."""

from __future__ import annotations

import json
from collections import Counter

from ma2pi.config.catalog import CATALOG, FIELD_TYPES, SCOPES, catalog_payload

_NUMERIC = {"integer", "number"}


def test_every_path_appears_exactly_once():
    counts = Counter(spec.path for spec in CATALOG)
    assert [path for path, count in counts.items() if count > 1] == []


def test_type_and_scope_are_known():
    for spec in CATALOG:
        assert spec.type in FIELD_TYPES, spec.path
        assert spec.scope in SCOPES, spec.path


def test_every_field_has_label_and_help():
    for spec in CATALOG:
        assert spec.label.strip(), spec.path
        assert spec.help.strip(), spec.path


def test_enum_fields_list_their_values_and_default_is_a_member():
    for spec in CATALOG:
        if spec.type == "enum":
            assert spec.enum, spec.path
            assert spec.default in spec.enum, spec.path
        else:
            assert spec.enum is None, spec.path


def test_numeric_fields_state_a_lower_bound():
    for spec in CATALOG:
        if spec.type in _NUMERIC:
            assert spec.min is not None or spec.min_ref is not None, spec.path
            if spec.min is not None and spec.max is not None:
                assert spec.min <= spec.max, spec.path
            if spec.default is None or spec.default == spec.off_value:
                continue
            if spec.min is not None and not spec.min_exclusive:
                assert spec.min <= spec.default, spec.path
            if spec.max is not None:
                assert spec.default <= spec.max, spec.path


def test_min_ref_points_at_a_catalog_sibling():
    paths = {spec.path for spec in CATALOG}
    for spec in CATALOG:
        if spec.min_ref is not None:
            assert spec.min_ref in paths, spec.path


def test_dynamic_segments_only_at_the_documented_places():
    dynamic = {spec.path for spec in CATALOG if "*" in spec.path}
    assert dynamic == {
        "mapping.screen_encoders.*",
        "profiles.*.led_feedback.protocol",
        "profiles.*.led_feedback.enabled",
        "profiles.*.led_feedback.led_notes",
        "profiles.*.led_feedback.frame_interval_ms",
        "profiles.*.led_feedback.refresh_interval_ms",
        "profiles.*.led_feedback.bright_level",
        "profiles.*.led_feedback.dark_level",
        "profiles.*.led_feedback.colors.*",
    }


def test_screen_encoder_slots_are_a_dynamic_assignment_reference():
    spec = next(item for item in CATALOG if item.path == "mapping.screen_encoders.*")
    assert (spec.key_min, spec.key_max) == (1, 4)
    assert (spec.min, spec.max) == (5, 10)
    assert spec.assignment and spec.scope == "mapping"


def test_scope_follows_the_section():
    for spec in CATALOG:
        if spec.path.startswith(("led.", "feedback.", "profiles.")):
            assert spec.scope == "device", spec.path
        elif spec.path.startswith("mapping."):
            assert spec.scope == "mapping", spec.path
        else:
            assert spec.scope == "global", spec.path


def test_payload_is_json_and_has_the_required_keys():
    payload = json.loads(json.dumps(catalog_payload()))
    assert payload["version"] == 1
    assert payload["color_names"] == {"green": 8, "red": 48, "white": 127}
    for entry in payload["fields"]:
        assert {"path", "group", "scope", "type", "default", "label", "help"} <= set(entry)
    assert len({entry["path"] for entry in payload["fields"]}) == len(payload["fields"])


def test_led_output_group_holds_the_switch_and_device():
    """``led.enabled`` / ``led.device`` sit in ``led.output``; ``led.mode`` is note and look."""

    by_path = {spec.path: spec for spec in CATALOG}
    assert by_path["led.enabled"].group == "led.output"
    assert by_path["led.device"].group == "led.output"
    mode = sorted(spec.path for spec in CATALOG if spec.group == "led.mode")
    assert mode == [
        "led.attribute_color",
        "led.brightness",
        "led.note",
        "led.screen_color",
    ]


def test_mcp_switches_are_catalogued_without_the_token():
    by_path = {spec.path: spec for spec in CATALOG}
    write = by_path["mcp.write"]
    allow = by_path["mcp.allow_commands"]
    assert write.group == allow.group == "mcp"
    assert write.scope == allow.scope == "global"
    assert write.type == allow.type == "boolean"
    assert write.default is False
    assert allow.default is False
    assert not write.restart_required
    assert not allow.restart_required
    assert "mcp.token" not in by_path


def test_restart_required_marks_the_web_listener():
    flagged = {spec.path for spec in CATALOG if spec.restart_required}
    assert flagged == {"web.bind", "web.port"}


def test_deprecated_fields_reach_the_payload():
    from ma2pi.config.catalog import CATALOG

    deprecated = sorted(spec.path for spec in CATALOG if spec.deprecated)
    assert deprecated == [
        "led.fine_control",
        "led.nipple_control",
        "mapping.screen_mode.momentary",
        "profiles.*.led_feedback.refresh_interval_ms",
    ]
    for spec in CATALOG:
        assert spec.to_payload().get("deprecated", False) is spec.deprecated
