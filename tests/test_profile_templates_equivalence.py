"""Compact and written-out profiles are the same configuration.

``tests/fixtures/midicraft_written.toml`` holds the six MIDICRAFT profiles and
layouts the way ``config.toml`` spelled them out before ``device-profile-files``;
``midicraft_compact.toml`` declares the same with ``bank_count``,
``control_groups`` and cell patterns.  Everything the rest of the program sees
(``ProfileConfig``, ``DeviceLayout``, the redacted configuration the API serves)
must be identical.
"""

from __future__ import annotations

import copy
import json
import tomllib
from pathlib import Path

import pytest

from ma2pi.config import ConfigError, parse_config
from ma2pi.web.serialize import redacted_config

FIXTURES = Path(__file__).resolve().parent / "fixtures"
MODELS = (
    "midicraft-enc",
    "midicraft-push",
    "midicraft-fade",
    "midicraft-turn",
    "midicraft-mix",
    "midicraft-spot",
)


def _fixture(name: str) -> dict:
    return tomllib.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _config(raw_config: dict, fixture: dict):
    """The shared configuration with the six models taken from ``fixture``."""

    data = copy.deepcopy(raw_config)
    for model in MODELS:
        data["profiles"][model] = fixture["profiles"][model]
        data["layouts"][model] = fixture["layouts"][model]
    return parse_config(data, source_path="<equivalence>")


@pytest.fixture
def written(raw_config):
    return _config(raw_config, _fixture("midicraft_written.toml"))


@pytest.fixture
def compact_fixture():
    return _fixture("midicraft_compact.toml")


def test_the_fixture_is_the_written_out_form():
    fixture = _fixture("midicraft_written.toml")
    for model in MODELS:
        profile = fixture["profiles"][model]
        assert "bank_count" not in profile and "control_groups" not in profile
        assert len(profile["banks"]) == 16
        assert all("count" not in cell for row in fixture["layouts"][model]["rows"] for cell in row["cells"])


def test_the_compact_fixture_is_much_smaller():
    written = (FIXTURES / "midicraft_written.toml").read_text().count("\n")
    compact = (FIXTURES / "midicraft_compact.toml").read_text().count("\n")
    assert compact * 5 < written


@pytest.mark.parametrize("model", MODELS)
def test_profile_and_layout_are_identical(raw_config, written, compact_fixture, model):
    compact = _config(raw_config, compact_fixture)
    assert compact.profiles[model] == written.profiles[model]
    assert compact.layouts[model] == written.layouts[model]


def test_the_redacted_configuration_is_identical(raw_config, written, compact_fixture):
    compact = _config(raw_config, compact_fixture)
    as_json = lambda config: json.loads(json.dumps(redacted_config(config)))  # noqa: E731
    assert as_json(compact) == as_json(written)


def test_the_expansion_is_not_vacuous(raw_config, compact_fixture):
    compact = _config(raw_config, compact_fixture)
    enc = compact.profiles["midicraft-enc"]
    assert len(enc.controls) == 30
    assert len(enc.banks) == 16
    assert len(compact.layouts["midicraft-enc"].rows) == 6


def test_another_group_count_breaks_the_equivalence(raw_config, written, compact_fixture):
    changed = copy.deepcopy(compact_fixture)
    changed["profiles"]["midicraft-fade"]["control_groups"][0]["count"] -= 1
    # The layout still names the removed control: the configuration is rejected.
    with pytest.raises(ConfigError):
        _config(raw_config, changed)
    # A count that stays valid on its own still differs from the written form.
    changed = copy.deepcopy(compact_fixture)
    changed["profiles"]["midicraft-fade"]["bank_count"] = 8
    assert _config(raw_config, changed).profiles["midicraft-fade"] != written.profiles["midicraft-fade"]
