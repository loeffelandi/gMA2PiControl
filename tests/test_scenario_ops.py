"""Convert, copy, title, delete and list scenarios (no HTTP)."""

from __future__ import annotations

import copy

import pytest
import tomlkit

from ma2pi.config import ConfigError, load_config
from ma2pi.config_store import (
    ConfigPaths,
    ScenarioConflict,
    apply_patch,
    commit_prepared,
    prepare_convert,
    prepare_create_scenario,
    prepare_delete_scenario,
    prepare_restore_standard,
    prepare_set_title,
    scenario_state,
)
from ma2pi.mapping import MappingEngine
from ma2pi.runtime import ConfigStore
from ma2pi.web.serialize import redacted_config

from .conftest import NullSink
from .test_scenario_fileset import _fileset, _show_file, _validate


def _monolith(tmp_path, raw_config) -> ConfigPaths:
    paths = ConfigPaths(state_dir=tmp_path / "state", etc_dir=tmp_path / "etc")
    paths.state_dir.mkdir()
    document = copy.deepcopy(raw_config)
    document["web"]["pin_enabled"] = False
    paths.config.write_text(tomlkit.dumps(document), encoding="utf-8")
    return paths


def _same_occupancy(left, right) -> None:
    for key in ("mapping", "graph", "graphs", "led"):
        assert redacted_config(left)[key] == redacted_config(right)[key]


def test_convert_keeps_effective_occupancy(tmp_path, raw_config):
    paths = _monolith(tmp_path, raw_config)
    before = load_config(paths.config)
    prepared = prepare_convert(paths, validate=_validate(paths))
    commit_prepared(paths, prepared, owner=None)
    after = load_config(paths.config)
    _same_occupancy(before, after)
    assert after.scenarios_dir == "scenarios.d"
    assert after.scenario.active == "standard"
    assert (paths.config.parent / "scenarios.d" / "standard.toml").is_file()
    assert "mapping" not in tomlkit.parse(paths.config.read_text(encoding="utf-8"))


def test_convert_write_error_on_main_leaves_the_old_state(tmp_path, raw_config):
    paths = _monolith(tmp_path, raw_config)
    before = paths.config.read_text(encoding="utf-8")
    prepared = prepare_convert(paths, validate=_validate(paths))
    from ma2pi.config_store import _atomic_write

    def writer(path, text, mode, owner):
        if path == paths.config:
            raise OSError("Abbruch vor der Hauptdatei")
        _atomic_write(path, text, mode, owner)

    with pytest.raises(OSError):
        commit_prepared(paths, prepared, owner=None, writer=writer)
    assert paths.config.read_text(encoding="utf-8") == before
    assert not (paths.config.parent / "scenarios.d" / "standard.toml").exists()


def test_second_convert_is_refused(tmp_path, raw_config):
    paths = _monolith(tmp_path, raw_config)
    commit_prepared(paths, prepare_convert(paths), owner=None)
    with pytest.raises(ScenarioConflict) as caught:
        prepare_convert(paths)
    assert caught.value.code == "scenarios_managed"


async def test_convert_via_store_bumps_generation(tmp_path, raw_config):
    from ma2pi.config_store.scenarios import convert_to_scenarios

    paths = _monolith(tmp_path, raw_config)
    config = load_config(paths.config)
    store = ConfigStore(config, MappingEngine(config, NullSink()), paths, owner=None)
    body = await convert_to_scenarios(store)
    assert body["managed"] is True
    assert body["generation"] == 1
    assert body["active"] == "standard"
    assert store.generation == 1


def test_copy_title_delete_and_list(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config)
    created = prepare_create_scenario(
        paths, "show", "Show", copy_from="standard", validate=_validate(paths)
    )
    commit_prepared(paths, created, owner=None)
    config = load_config(paths.config)
    assert {item.id: item.title for item in config.scenarios} == {
        "standard": "Standard",
        "show": "Show",
    }
    assert config.scenario.active == "standard"
    assert scenario_state(config, 0)["scenarios"][0]["id"] in {"show", "standard"}

    renamed = prepare_set_title(paths, "show", "Abend", validate=_validate(paths))
    commit_prepared(paths, renamed, owner=None)
    assert load_config(paths.config).scenarios[-1].title == "Abend" or any(
        item.title == "Abend" for item in load_config(paths.config).scenarios
    )

    with pytest.raises(ScenarioConflict) as caught:
        prepare_delete_scenario(paths, "standard", validate=_validate(paths))
    assert caught.value.code == "scenario_active"

    deleted = prepare_delete_scenario(paths, "show", validate=_validate(paths))
    commit_prepared(paths, deleted, owner=None)
    assert {item.id for item in load_config(paths.config).scenarios} == {"standard"}

    with pytest.raises(ScenarioConflict) as caught:
        prepare_delete_scenario(paths, "standard", validate=_validate(paths))
    assert caught.value.code == "scenario_last"


def test_duplicate_id_is_refused(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config)
    with pytest.raises(ScenarioConflict) as caught:
        prepare_create_scenario(paths, "standard", "Nochmal", validate=_validate(paths))
    assert caught.value.code == "scenario_exists"


def test_restore_standard_from_package_resets_standard_only(tmp_path, raw_config):
    from ma2pi.config_store.scenarios import packaged_standard

    paths = _fileset(tmp_path, raw_config, {"show.toml": _show_file(raw_config)})
    apply_patch(
        paths,
        {"mapping": {"topology_interval_ms": 5000}},
        owner=None,
        validate=_validate(paths),
    )
    show_before = (paths.config.parent / "scenarios.d" / "show.toml").read_text(
        encoding="utf-8"
    )
    prepared = prepare_restore_standard(
        paths, validate=_validate(paths), source=packaged_standard()
    )
    commit_prepared(paths, prepared, owner=None)
    assert load_config(paths.config).mapping.topology_interval_ms != 5000
    assert (paths.config.parent / "scenarios.d" / "show.toml").read_text(
        encoding="utf-8"
    ) == show_before
    assert (paths.config.parent / "scenarios.d" / "standard.toml").read_text(
        encoding="utf-8"
    ) == packaged_standard()


def test_restore_standard_rejects_unknown_controls_without_writing(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config, {"show.toml": _show_file(raw_config)})
    apply_patch(
        paths,
        {"mapping": {"topology_interval_ms": 5000}},
        owner=None,
        validate=_validate(paths),
    )
    before = {
        name: (paths.config.parent / "scenarios.d" / name).read_text(encoding="utf-8")
        for name in ("standard.toml", "show.toml")
    }
    bad = (
        '[scenario]\ntitle = "Standard"\n\n'
        '[mapping.keys.gibt_es_nicht]\nhardkey = "Fix"\n'
    )
    with pytest.raises(ConfigError) as caught:
        prepare_restore_standard(paths, validate=_validate(paths), source=bad)
    assert caught.value.path == "mapping.keys.gibt_es_nicht"
    after = {
        name: (paths.config.parent / "scenarios.d" / name).read_text(encoding="utf-8")
        for name in ("standard.toml", "show.toml")
    }
    assert after == before


def test_restore_standard_replaces_only_that_file(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config, {"show.toml": _show_file(raw_config)})
    apply_patch(
        paths,
        {"mapping": {"topology_interval_ms": 5000}},
        owner=None,
        validate=_validate(paths),
    )
    default = (paths.config.parent / "scenarios.d" / "show.toml").read_text(
        encoding="utf-8"
    )
    # packaged file is not required: pass the untouched show file as a stand-in default
    show_before = default
    prepared = prepare_restore_standard(
        paths, validate=_validate(paths), source=show_before
    )
    commit_prepared(paths, prepared, owner=None)
    assert load_config(paths.config).mapping.keys == {}
    assert (paths.config.parent / "scenarios.d" / "show.toml").read_text(
        encoding="utf-8"
    ) == show_before
