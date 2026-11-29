"""The catalog states exactly what the parsers accept (ADR-0029).

Every catalog entry is checked against ``parse_config``: its default, its
lower and upper bound and the value just below the minimum.  A second group of
tests keeps the catalog complete: every editable field of the managed sections
is in the catalog once or in the justified exception list.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from ma2pi.config import (
    AccelerationSettings,
    AppConfig,
    ConfigError,
    FeedbackSettings,
    LedFeedbackProfile,
    LedSettings,
    McpSettings,
    ResolutionSet,
    ScreenModeSettings,
    ValueAccelerationSettings,
    WebSettings,
)
from ma2pi.config.catalog import CATALOG, FieldSpec
from ma2pi.config.connection import Ma2Settings
from ma2pi.config.scenarios.model import ScenarioSettings
from ma2pi.palette import PALETTE

PROFILE = "asl-mk2-e4b3"
MODIFIER = "asl_button_2"
#: Companion values that keep two related fields from rejecting each other.
_COMPANIONS: dict[str, dict[str, Any]] = {
    "led.brightness_channel": {"led.color_channel": 9},
    "led.color_channel": {"led.brightness_channel": 8},
    "web.pin_enabled": {"web.pin": "123456"},
}


def _set(data: dict, dotted: str, value: Any) -> None:
    node = data
    parts = dotted.split(".")
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = value


def _concrete(spec: FieldSpec | str) -> str:
    path = spec if isinstance(spec, str) else spec.path
    path = path.replace("profiles.*", f"profiles.{PROFILE}")
    if path.endswith("colors.*"):
        return path[:-1] + "green"
    if path.endswith("screen_encoders.*"):
        return path[:-1] + "1"
    return path


def _mutator(spec: FieldSpec, value: Any):
    path = _concrete(spec)

    def mutate(data: dict) -> None:
        if spec.path.startswith("profiles.*"):
            fb = f"profiles.{PROFILE}.led_feedback"
            _set(data, fb, {})
            if spec.visible_when is not None:
                _set(data, f"{fb}.{spec.visible_when[0]}", spec.visible_when[1])
        for companion, companion_value in _COMPANIONS.get(spec.path, {}).items():
            _set(data, companion, companion_value)
        _set(data, path, value)

    return mutate


def _accepted(make_config, spec: FieldSpec, value: Any) -> None:
    make_config(_mutator(spec, value))


def _rejected(make_config, spec: FieldSpec, value: Any) -> None:
    with pytest.raises(ConfigError) as info:
        make_config(_mutator(spec, value))
    assert info.value.path.startswith(_concrete(spec)), info.value


_BOUNDED = [spec for spec in CATALOG if spec.type in {"integer", "number", "note", "color-index", "led-level"}]
_ids = lambda spec: spec.path  # noqa: E731


def _lower_probe(spec: FieldSpec, raw_default: dict[str, Any]) -> tuple[Any, Any]:
    """``(accepted, rejected)`` just around the lower bound."""

    if spec.min_ref is not None:
        base = raw_default[spec.min_ref]
        return base + 1, base
    assert spec.min is not None
    if spec.min_exclusive:
        step = spec.step or 1
        return step, spec.min
    below = spec.min - (spec.step if spec.type == "number" and spec.step and spec.step < 1 else 1)
    return spec.min, below


@pytest.fixture
def defaults() -> dict[str, Any]:
    return {spec.path: spec.default for spec in CATALOG}


@pytest.mark.parametrize("spec", _BOUNDED, ids=_ids)
def test_lower_bound_is_accepted_and_below_is_rejected(make_config, spec, defaults):
    accepted, rejected = _lower_probe(spec, defaults)
    _accepted(make_config, spec, accepted)
    _rejected(make_config, spec, rejected)


@pytest.mark.parametrize("spec", [s for s in _BOUNDED if s.max is not None], ids=_ids)
def test_upper_bound_is_accepted_and_above_is_rejected(make_config, spec):
    _accepted(make_config, spec, spec.max)
    _rejected(make_config, spec, spec.max + 1)


@pytest.mark.parametrize("spec", [s for s in _BOUNDED if s.off_value is not None], ids=_ids)
def test_off_value_is_accepted(make_config, spec):
    _accepted(make_config, spec, spec.off_value)


@pytest.mark.parametrize("spec", [s for s in CATALOG if s.type == "enum"], ids=_ids)
def test_every_enum_value_is_accepted_and_others_are_not(make_config, spec):
    for value in spec.enum:
        _accepted(make_config, spec, value)
    _rejected(make_config, spec, "nicht-in-der-liste")


@pytest.mark.parametrize("spec", [s for s in CATALOG if s.type == "boolean"], ids=_ids)
def test_boolean_fields_take_both_values_and_nothing_else(make_config, spec):
    _accepted(make_config, spec, True)
    _accepted(make_config, spec, False)
    _rejected(make_config, spec, "ja")


@pytest.mark.parametrize("spec", [s for s in CATALOG if s.type == "control-ref"], ids=_ids)
def test_control_refs_resolve_and_unknown_names_are_rejected(make_config, spec):
    _accepted(make_config, spec, MODIFIER)
    _rejected(make_config, spec, "gibt-es-nicht")


@pytest.mark.parametrize("spec", [s for s in CATALOG if s.type == "note-list"], ids=_ids)
def test_note_lists_take_profile_notes_only(make_config, spec):
    config = make_config()
    profile = config.profiles[PROFILE]
    notes = sorted({*profile.notes, *(n for bank in profile.banks for n in bank.notes)})
    _accepted(make_config, spec, [notes[0]])
    _rejected(make_config, spec, [128])


@pytest.mark.parametrize("spec", [s for s in CATALOG if s.type == "text"], ids=_ids)
def test_text_fields_take_strings_only(make_config, spec):
    _rejected(make_config, spec, 5)
    sample = spec.default if isinstance(spec.default, str) and spec.default else "127.0.0.1"
    _accepted(make_config, spec, sample)


@pytest.mark.parametrize("spec", [s for s in CATALOG if s.type == "device-ref"], ids=_ids)
def test_device_refs_take_strings_only(make_config, spec):
    _rejected(make_config, spec, 5)
    _accepted(make_config, spec, PROFILE)


# ---- defaults ---------------------------------------------------------------


def _reset(data: dict) -> None:
    """Section tables present but empty: every key shows its parser default."""

    for section in ("led", "feedback", "web", "mcp"):
        data[section] = {}
    mapping = data.setdefault("mapping", {})
    for section in ("encoder_resolution", "encoder_acceleration", "value_acceleration", "screen_mode"):
        mapping[section] = {}
    data["profiles"][PROFILE]["led_feedback"] = {}


_ATTR: dict[str, tuple[str, ...]] = {
    "mapping.encoder_acceleration": ("mapping", "acceleration"),
    "mapping.value_acceleration": ("mapping", "value_acceleration"),
    "mapping.encoder_resolution": ("mapping", "resolution"),
    "mapping.screen_mode": ("mapping", "screen_mode"),
}
_MODIFIER_ATTR = {"fine": "fine_modifier", "ultra": "ultra_modifier", "cycle": "cycle_modifier"}


def _effective(config: AppConfig, path: str) -> Any:
    if path.startswith("profiles.*."):
        node: Any = config.profiles[PROFILE]
        parts = path.removeprefix("profiles.*.").split(".")
        parts[-1] = {"led_notes": "notes"}.get(parts[-1], parts[-1])
    else:
        for prefix, attrs in _ATTR.items():
            if path.startswith(prefix + "."):
                node = config
                for attr in attrs:
                    node = getattr(node, attr)
                parts = path.removeprefix(prefix + ".").split(".")
                if parts[0] == "modifiers":
                    parts = [_MODIFIER_ATTR[parts[1]]]
                break
        else:
            node = config
            parts = path.split(".")
    for part in parts:
        node = getattr(node, part)
    return node


_WITH_DEFAULT = [spec for spec in CATALOG if spec.default is not None]


@pytest.mark.parametrize("spec", _WITH_DEFAULT, ids=_ids)
def test_catalog_default_is_the_effective_default(make_config, spec):
    config = make_config(_reset)
    assert _effective(config, spec.path) == spec.default


def test_catalog_default_is_accepted_when_written_explicitly(make_config):
    for spec in CATALOG:
        if spec.default is None or "colors" in spec.path:
            continue
        _accepted(make_config, spec, spec.default)


def test_unset_modifier_refs_and_note_lists_default_to_nothing(make_config):
    config = make_config(_reset)
    assert config.mapping.resolution.fine_modifier == ""
    assert config.mapping.resolution.ultra_modifier == ""
    assert config.mapping.resolution.cycle_modifier == ""
    assert config.profiles[PROFILE].led_feedback.notes is None


# ---- coverage ---------------------------------------------------------------

_MANAGED_TOP = {"led", "feedback", "web", "mcp", "mapping", "profiles", "scenario"}

#: Sections that keep their hand-built forms for now (``Handformulare bleiben
#: unverändert, bis die Abschnitte abgelöst sind``).  A new ``AppConfig`` field
#: must be listed here or in the catalog; the test fails otherwise.
UNMANAGED_SECTIONS = {
    "ma2": "Verbindungsseite (Ma2Page) mit Verbindungstest; Passwortquelle ist geheim",
    "reconnect": "Expertenwerte der Verbindung, nur in der Rohkonfiguration",
    "rate_limit": "Expertenwerte der Ratenbegrenzung, nur in der Rohkonfiguration",
    "logging": "Erweitert-Seite mit Log-Level",
    "screen_helper": "Erweitert-Seite mit Helfer-Adresse",
    "midi_remote": "Erweitert-Seite mit MIDI-Remote-Einstellungen",
    "power": "Erweitert-Seite mit Shutdown-Einstellungen",
    "devices": "Geräte-Tab: Erkennung und Zuordnung zu Profilen",
    "hardkeys": "Hardkey-Codes, nur in der Rohkonfiguration",
    "layouts": "Geräteoberflächen im Geräte-Tab",
    "graph": "Verdrahtung: Knotenkatalog unter /api/graph/nodes, Editor im Teil B (wiring-graph-editor)",
    "graphs": "Verdrahtung: Knotenkatalog unter /api/graph/nodes, Editor im Teil B (wiring-graph-editor)",
}
#: Fields of a managed section that are not catalogued, with the reason.
EXCEPTIONS = {
    "web.pin": "Geheimnis: die PIN verlässt den Daemon nie (nur pin_set im Status)",
    "mcp.token": "Geheimnis: das MCP-Token verlässt den Daemon nie (nur token_set im Status)",
    "ma2.password_file": "Geheimnis: Pfad der Passwortquelle wird nie ausgeliefert",
    "ma2.password_env": "Geheimnis: Name der Passwortquelle wird nie ausgeliefert",
}


def _fields(cls: type, prefix: str, rename: dict[str, str] | None = None) -> set[str]:
    rename = rename or {}
    return {f"{prefix}.{rename.get(f.name, f.name)}" for f in dataclasses.fields(cls)}


def _introspected() -> set[str]:
    paths = set()
    paths |= _fields(LedSettings, "led")
    paths |= _fields(FeedbackSettings, "feedback")
    paths |= _fields(WebSettings, "web")
    paths |= _fields(McpSettings, "mcp")
    paths |= _fields(ScenarioSettings, "scenario")
    paths |= _fields(Ma2Settings, "ma2")
    paths |= _fields(ScreenModeSettings, "mapping.screen_mode")
    paths |= _fields(AccelerationSettings, "mapping.encoder_acceleration")
    paths |= _fields(ValueAccelerationSettings, "mapping.value_acceleration")
    for kind in ("wheel", "attribute"):
        paths |= _fields(ResolutionSet, f"mapping.encoder_resolution.{kind}")
    paths |= {f"mapping.encoder_resolution.modifiers.{key}" for key in _MODIFIER_ATTR}
    paths |= _fields(
        LedFeedbackProfile, "profiles.*.led_feedback", {"notes": "led_notes", "colors": "colors.*"}
    )
    paths.add("mapping.screen_encoders.*")
    return paths


def test_every_editable_field_is_catalogued_or_justified():
    catalogued = {spec.path for spec in CATALOG}
    managed = {path for path in _introspected() if not path.startswith("ma2.")}
    missing = managed - catalogued - set(EXCEPTIONS)
    assert missing == set(), f"nicht im Katalog und nicht begründet: {sorted(missing)}"


def test_no_catalog_entry_points_at_a_removed_field():
    stale = {spec.path for spec in CATALOG} - _introspected()
    assert stale == set(), f"veraltete Katalogpfade: {sorted(stale)}"


def test_exceptions_exist_and_are_not_catalogued_and_have_a_reason():
    catalogued = {spec.path for spec in CATALOG}
    for path, reason in EXCEPTIONS.items():
        assert path in _introspected(), f"veraltete Ausnahme {path}"
        assert path not in catalogued, f"{path} ist Ausnahme und im Katalog"
        assert reason.strip(), path


def test_secrets_are_never_catalogued():
    assert not [spec for spec in CATALOG if spec.secret]
    assert not {spec.path for spec in CATALOG} & set(EXCEPTIONS)


def test_every_config_section_is_managed_or_justified():
    # profiles_dir/profile_files/scenarios* sind Herkunftsangaben des Loaders
    # (nicht per API änderbar, ausser scenario.active über den Katalog).
    not_sections = {
        "schema_version",
        "source_path",
        "profiles_dir",
        "profile_files",
        "scenarios_dir",
        "scenario_files",
        "scenarios",
    }
    sections = {f.name for f in dataclasses.fields(AppConfig)} - not_sections
    assert sections - _MANAGED_TOP - set(UNMANAGED_SECTIONS) == set(), (
        "neuer Config-Abschnitt: in den Katalog aufnehmen oder in UNMANAGED_SECTIONS begründen"
    )
    assert not set(UNMANAGED_SECTIONS) & _MANAGED_TOP
    assert all(reason.strip() for reason in UNMANAGED_SECTIONS.values())


def test_palette_names_are_the_dynamic_colour_keys():
    spec = next(item for item in CATALOG if item.path.endswith("colors.*"))
    assert spec.key_enum == tuple(PALETTE)
