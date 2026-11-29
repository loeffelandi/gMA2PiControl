"""Writing, backing up and restoring a configuration with scenario files."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from ma2pi.config import ConfigError, load_config, parse_config
from ma2pi.config_store import (
    ConfigPaths,
    apply_patch,
    commit_prepared,
    create_backup,
    list_backups,
    prepare_patch,
    prepare_restore,
)
from ma2pi.mapping import MappingEngine
from ma2pi.runtime import ConfigStore

from .conftest import NullSink
from .test_scenario_files import _split, _write_set


def _fileset(tmp_path, raw_config, extras=None) -> ConfigPaths:
    main, files = _split(raw_config, extras)
    main["web"]["pin_enabled"] = False
    paths = ConfigPaths(state_dir=tmp_path / "state", etc_dir=tmp_path / "etc")
    _write_set(paths.state_dir, main, files)
    return paths


def _texts(paths: ConfigPaths) -> dict[str, str]:
    base = paths.config.parent
    names = [paths.config, *sorted((base / "scenarios.d").glob("*.toml"))]
    return {
        str(path.relative_to(base)): path.read_text(encoding="utf-8") for path in names
    }


def _validate(paths):
    return lambda raw: parse_config(raw, source_path=str(paths.config))


def _show_file(raw_config) -> dict:
    _, files = _split(raw_config)
    show = copy.deepcopy(files["standard.toml"])
    show["scenario"] = {"title": "Show"}
    show["mapping"] = copy.deepcopy(show["mapping"])
    show["mapping"]["keys"] = {}
    return show


def test_mapping_patch_changes_only_the_active_scenario_file(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config, {"show.toml": _show_file(raw_config)})
    before = _texts(paths)
    show_before = before["scenarios.d/show.toml"]

    apply_patch(
        paths,
        {"mapping": {"topology_interval_ms": 3000}},
        owner=None,
        validate=_validate(paths),
    )
    after = _texts(paths)
    changed = {name for name in before if before[name] != after[name]}
    assert changed == {"scenarios.d/standard.toml"}
    assert after["scenarios.d/show.toml"] == show_before
    assert load_config(paths.config).mapping.topology_interval_ms == 3000


def test_mixed_patch_writes_scenario_and_main(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config)
    prepared = prepare_patch(
        paths,
        {"mapping": {"topology_interval_ms": 3000}, "ma2": {"host": "10.0.0.2"}},
        owner=None,
        validate=_validate(paths),
    )
    order: list[str] = []

    def spy(path, text, mode, owner):
        order.append(path.name)
        from ma2pi.config_store import _atomic_write

        _atomic_write(path, text, mode, owner)

    commit_prepared(paths, prepared, owner=None, writer=spy)
    assert order == ["standard.toml", "config.toml"]
    config = load_config(paths.config)
    assert config.mapping.topology_interval_ms == 3000
    assert config.ma2.host == "10.0.0.2"


@pytest.mark.parametrize("fail_on", ["standard.toml", "config.toml"])
def test_write_error_rolls_every_file_back(tmp_path, raw_config, fail_on):
    paths = _fileset(tmp_path, raw_config)
    before = _texts(paths)
    prepared = prepare_patch(
        paths,
        {"mapping": {"topology_interval_ms": 3000}, "logging": {"level": "DEBUG"}},
        owner=None,
        validate=_validate(paths),
    )
    from ma2pi.config_store import _atomic_write

    def writer(path, text, mode, owner):
        if path.name == fail_on:
            raise OSError(f"Abbruch bei {fail_on}")
        _atomic_write(path, text, mode, owner)

    with pytest.raises(OSError):
        commit_prepared(paths, prepared, owner=None, writer=writer)
    assert _texts(paths) == before


def test_unknown_active_in_a_patch_is_a_field_error(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config)
    before = _texts(paths)
    with pytest.raises(ConfigError) as caught:
        prepare_patch(
            paths,
            {"scenario": {"active": "gibtsnicht"}},
            owner=None,
            validate=_validate(paths),
        )
    assert caught.value.path == "scenario.active"
    assert _texts(paths) == before


def test_switching_active_writes_only_the_main_file(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config, {"show.toml": _show_file(raw_config)})
    before = _texts(paths)
    apply_patch(
        paths, {"scenario": {"active": "show"}}, owner=None, validate=_validate(paths)
    )
    after = _texts(paths)
    changed = {name for name in before if before[name] != after[name]}
    assert changed == {"config.toml"}
    config = load_config(paths.config)
    assert config.scenario.active == "show"
    assert config.mapping.keys == {}


async def test_store_validate_and_apply_switch_active(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config, {"show.toml": _show_file(raw_config)})
    config = load_config(paths.config)
    store = ConfigStore(config, MappingEngine(config, NullSink()), paths, owner=None)
    candidate = store.validate({"scenario": {"active": "show"}})
    assert candidate.scenario.active == "show"
    assert store.config.scenario.active == "standard"
    applied = await store.apply({"scenario": {"active": "show"}})
    assert applied.scenario.active == "show"
    assert store.generation == 1
    assert load_config(paths.config).scenario.active == "show"


def test_backup_and_restore_two_scenarios(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config, {"show.toml": _show_file(raw_config)})
    apply_patch(
        paths, {"scenario": {"active": "show"}}, owner=None, validate=_validate(paths)
    )
    saved = _texts(paths)
    entry = create_backup(paths, owner=None)
    assert entry["kind"] == "set"

    apply_patch(
        paths,
        {"scenario": {"active": "standard"}},
        owner=None,
        validate=_validate(paths),
    )
    (paths.config.parent / "scenarios.d" / "show.toml").unlink()
    apply_patch(
        paths,
        {"mapping": {"topology_interval_ms": 4000}},
        owner=None,
        validate=_validate(paths),
    )
    assert not (paths.config.parent / "scenarios.d" / "show.toml").exists()
    assert load_config(paths.config).mapping.topology_interval_ms == 4000

    prepared = prepare_restore(paths, entry["id"])
    commit_prepared(paths, prepared, owner=None)
    assert _texts(paths) == saved
    restored = load_config(paths.config)
    assert restored.scenario.active == "show"
    assert {item.id for item in restored.scenarios} == {"show", "standard"}
    assert list_backups(paths)


def test_main_only_change_does_not_rewrite_scenario_files(tmp_path, raw_config):
    paths = _fileset(tmp_path, raw_config)
    prepared = prepare_patch(
        paths, {"logging": {"level": "DEBUG"}}, owner=None, validate=_validate(paths)
    )
    written: list[Path] = []

    def spy(path, text, mode, owner):
        written.append(path)
        from ma2pi.config_store import _atomic_write

        _atomic_write(path, text, mode, owner)

    commit_prepared(paths, prepared, owner=None, writer=spy)
    assert written == [paths.config]
