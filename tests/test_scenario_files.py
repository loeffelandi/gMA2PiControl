"""``scenarios_dir``: one file per scenario, merged into the active occupancy."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import tomlkit

from ma2pi.config import ConfigError, load_config, parse_config
from ma2pi.config_store import ConfigPaths
from ma2pi.mapping import MappingEngine
from ma2pi.runtime import ConfigStore
from ma2pi.web.serialize import redacted_config

from .conftest import NullSink

OCCUPANCY = ("mapping", "graph", "graphs", "led")


def _redacted(config) -> dict:
    return json.loads(json.dumps(redacted_config(config)))


def _split(
    raw: dict, extras: dict[str, dict] | None = None
) -> tuple[dict, dict[str, dict]]:
    """Main table without occupancy sections, plus ``standard.toml`` (and extras)."""

    main = copy.deepcopy(raw)
    standard = {"scenario": {"title": "Standard"}}
    for key in OCCUPANCY:
        if key in main:
            standard[key] = main.pop(key)
    main["scenarios_dir"] = "scenarios.d"
    main["scenario"] = {"active": "standard"}
    files = {"standard.toml": standard}
    if extras:
        files.update(copy.deepcopy(extras))
    return main, files


def _write_set(
    base: Path, main: dict, files: dict[str, dict], directory="scenarios.d"
) -> Path:
    base.mkdir(parents=True, exist_ok=True)
    (base / directory).mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (base / directory / name).write_text(tomlkit.dumps(content), encoding="utf-8")
    path = base / "config.toml"
    path.write_text(tomlkit.dumps(main), encoding="utf-8")
    return path


def _reader(files):
    return lambda directory: files


def test_without_scenarios_dir_the_implicit_standard_is_active(raw_config):
    config = parse_config(raw_config, source_path="<test>")
    assert config.scenarios_dir is None
    assert config.scenario.active == "standard"
    assert [(item.id, item.title) for item in config.scenarios] == [
        ("standard", "Standard")
    ]
    assert config.scenario_files == {}


@pytest.mark.parametrize(
    "value", ["/etc/ma2pi/scenarios.d", "../other", "a/../../b", "C:/x", "", "."]
)
def test_scenarios_dir_must_be_a_relative_path_inside(raw_config, value):
    main, files = _split(raw_config)
    main["scenarios_dir"] = value
    with pytest.raises(ConfigError) as caught:
        parse_config(main, read_scenario_files=_reader(files))
    assert caught.value.path == "scenarios_dir"


def test_scenarios_dir_must_be_a_string(raw_config):
    main, files = _split(raw_config)
    main["scenarios_dir"] = 5
    with pytest.raises(ConfigError, match="scenarios_dir"):
        parse_config(main, read_scenario_files=_reader(files))


def test_patch_on_scenarios_dir_is_discarded(tmp_path, raw_config):
    main, files = _split(raw_config)
    path = _write_set(tmp_path, main, files)
    config = load_config(path)
    paths = ConfigPaths(state_dir=tmp_path, etc_dir=tmp_path / "etc")
    store = ConfigStore(config, MappingEngine(config, NullSink()), paths, owner=None)
    cleaned = store._clean_patch(
        {"scenarios_dir": "/etc/passwd.d", "logging": {"level": "DEBUG"}}, None
    )
    assert "scenarios_dir" not in cleaned
    assert cleaned["logging"]["level"] == "DEBUG"


def test_config_without_both_keys_stays_valid(raw_config):
    assert "scenarios_dir" not in raw_config and "scenario" not in raw_config
    config = parse_config(raw_config, source_path="<test>")
    assert config.mapping.keys and config.scenario.active == "standard"


def test_valid_scenario_file_is_loaded(raw_config):
    monolith = parse_config(raw_config, source_path="x")
    main, files = _split(raw_config)
    config = parse_config(main, read_scenario_files=_reader(files))
    assert config.scenario.active == "standard"
    assert config.scenarios[0].title == "Standard"
    assert _redacted(config)["mapping"] == _redacted(monolith)["mapping"]
    assert _redacted(config)["led"] == _redacted(monolith)["led"]


def test_foreign_section_in_a_scenario_file_is_rejected(raw_config):
    main, files = _split(raw_config)
    files["standard.toml"]["devices"] = {}
    with pytest.raises(ConfigError) as caught:
        parse_config(main, read_scenario_files=_reader(files))
    assert caught.value.file == "scenarios.d/standard.toml"
    assert caught.value.path == "devices"
    assert "scenarios.d/standard.toml:devices" in str(caught.value)


@pytest.mark.parametrize(
    "name", ["Standard.toml", "mein szenario.toml", "show.v2.toml"]
)
def test_file_name_must_be_a_scenario_id(raw_config, name):
    main, files = _split(raw_config)
    files[name] = files.pop("standard.toml")
    with pytest.raises(ConfigError) as caught:
        parse_config(main, read_scenario_files=_reader(files))
    assert caught.value.file == f"scenarios.d/{name}"
    assert "Kennung" in str(caught.value) or "Dateiname" in str(caught.value)


def test_empty_directory_is_readable_but_active_is_unknown(raw_config):
    main, _ = _split(raw_config)
    with pytest.raises(ConfigError) as caught:
        parse_config(main, read_scenario_files=_reader({}))
    assert caught.value.path == "scenario.active"


def test_title_is_required(raw_config):
    main, files = _split(raw_config)
    files["standard.toml"]["scenario"] = {}
    with pytest.raises(ConfigError) as caught:
        parse_config(main, read_scenario_files=_reader(files))
    assert caught.value.file == "scenarios.d/standard.toml"
    assert "title" in caught.value.path


def test_only_the_active_scenario_applies(raw_config):
    main, files = _split(raw_config)
    show = copy.deepcopy(files["standard.toml"])
    show["scenario"] = {"title": "Show"}
    show["mapping"] = copy.deepcopy(show["mapping"])
    show["mapping"]["keys"] = {}
    files["show.toml"] = show
    main["scenario"] = {"active": "show"}
    config = parse_config(main, read_scenario_files=_reader(files))
    assert config.scenario.active == "show"
    assert config.mapping.keys == {}
    assert {item.id for item in config.scenarios} == {"show", "standard"}


def test_mapping_in_the_main_file_is_rejected_when_scenarios_dir_is_set(raw_config):
    main, files = _split(raw_config)
    main["mapping"] = {"keys": {}}
    with pytest.raises(ConfigError) as caught:
        parse_config(main, read_scenario_files=_reader(files))
    assert caught.value.path == "mapping"


def test_unknown_active_scenario_is_rejected(raw_config):
    main, files = _split(raw_config)
    main["scenario"] = {"active": "gibtsnicht"}
    with pytest.raises(ConfigError) as caught:
        parse_config(main, read_scenario_files=_reader(files))
    assert caught.value.path == "scenario.active"


def test_legacy_config_matches_the_split_effective_config(raw_config):
    monolith = parse_config(raw_config, source_path="x")
    main, files = _split(raw_config)
    split = parse_config(main, read_scenario_files=_reader(files))
    left = _redacted(monolith)
    right = _redacted(split)
    for key in ("mapping", "graph", "graphs", "led"):
        assert left[key] == right[key]


def test_redacted_config_lists_scenarios_and_active(raw_config):
    main, files = _split(raw_config)
    config = parse_config(main, read_scenario_files=_reader(files))
    payload = redacted_config(config)
    assert payload["scenario"] == {"active": "standard"}
    assert payload["scenarios_dir"] == "scenarios.d"
    assert payload["scenarios"] == [{"id": "standard", "title": "Standard"}]


def test_without_a_reader_scenarios_dir_is_refused(raw_config):
    main, _ = _split(raw_config)
    with pytest.raises(ConfigError, match="scenarios_dir"):
        parse_config(main)


def test_missing_directory_names_the_directory(tmp_path, raw_config):
    main, _ = _split(raw_config)
    path = tmp_path / "config.toml"
    path.write_text(tomlkit.dumps(main), encoding="utf-8")
    with pytest.raises(ConfigError, match="scenarios.d"):
        load_config(path)
