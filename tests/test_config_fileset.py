"""Writing, backing up and restoring a configuration made of several files."""

from __future__ import annotations

import os
import stat
import tomllib
from pathlib import Path

import pytest
import tomlkit

from ma2pi.config import ConfigError, load_config, parse_config
from ma2pi.config_store import (
    LAST_GOOD,
    BackupError,
    ConfigPaths,
    apply_patch,
    commit_prepared,
    create_backup,
    ensure_layout,
    list_backups,
    prepare_patch,
    prepare_restore,
    rotate_backups,
)
from ma2pi.mapping import MappingEngine
from ma2pi.runtime import ConfigStore

from .conftest import NullSink
from .test_profile_files import FILE_PROFILES, _split, _write_set

ENC = "midicraft-enc"


def _compact(files: dict[str, dict]) -> None:
    """Swap the written-out MIDICRAFT profiles for their compact form (same meaning)."""

    compact = tomllib.loads((Path(__file__).parent / "fixtures" / "midicraft_compact.toml").read_text(encoding="utf-8"))
    for file_name, content in files.items():
        name = file_name.removesuffix(".toml")
        content["profile"] = compact["profiles"][name]
        layout = dict(compact["layouts"][name])
        layout.pop("profile")
        content["layout"] = layout


@pytest.fixture
def fileset(tmp_path, raw_config):
    """A state directory holding config.toml and two profile files."""

    main, files = _split(raw_config)
    main["web"]["pin_enabled"] = False
    _compact(files)
    paths = ConfigPaths(state_dir=tmp_path / "state", etc_dir=tmp_path / "etc")
    _write_set(paths.state_dir, main, files)
    return paths


def _texts(paths: ConfigPaths) -> dict[str, str]:
    base = paths.config.parent
    names = [paths.config, *sorted((base / "profiles.d").glob("*.toml"))]
    return {str(path.relative_to(base)): path.read_text(encoding="utf-8") for path in names}


def _validate(paths):
    return lambda raw: parse_config(raw, source_path=str(paths.config))


def _bank_patch(paths: ConfigPaths):
    config = load_config(paths.config)
    banks = [
        {"number": bank.number, "channel": bank.channel, "notes": {str(n): c for n, c in bank.notes.items()}}
        for bank in config.profiles[ENC].banks
    ]
    banks[1]["notes"] = dict(banks[0]["notes"])
    return {"profiles": {ENC: {"banks": banks}}}


def test_learning_a_bank_changes_only_the_profile_file(fileset):
    before = _texts(fileset)
    apply_patch(fileset, _bank_patch(fileset), owner=None, validate=_validate(fileset))
    after = _texts(fileset)

    changed = {name for name in before if before[name] != after[name]}
    assert changed == {f"profiles.d/{ENC}.toml"}
    assert after[f"profiles.d/{ENC}.toml"].count("[[profile.banks]]") == 2
    assert "bank_count" in after[f"profiles.d/{ENC}.toml"]
    assert load_config(fileset.config).profiles[ENC].banks[1].notes


def test_backup_holds_the_complete_previous_set(fileset):
    before = _texts(fileset)
    apply_patch(fileset, _bank_patch(fileset), owner=None, validate=_validate(fileset))

    sets = [item for item in list_backups(fileset) if item["kind"] == "set" and not item["last_good"]]
    assert len(sets) == 1
    backup = fileset.backups / sets[0]["id"]
    assert (backup / "config.toml").read_text(encoding="utf-8") == before["config.toml"]
    for name in FILE_PROFILES:
        assert (backup / "profiles.d" / f"{name}.toml").read_text(encoding="utf-8") == before[f"profiles.d/{name}.toml"]
    assert sets[0]["size"] == sum(len(t.encode()) for t in before.values())
    last_good = fileset.backups / "last-good"
    assert (last_good / "config.toml").read_text(encoding="utf-8") == before["config.toml"]
    assert not (fileset.backups / LAST_GOOD).exists()


def test_main_only_change_does_not_rewrite_profile_files(fileset):
    prepared = prepare_patch(fileset, {"logging": {"level": "DEBUG"}}, owner=None, validate=_validate(fileset))
    written: list[Path] = []

    def spy(path, text, mode, owner):
        written.append(path)
        from ma2pi.config_store import _atomic_write

        _atomic_write(path, text, mode, owner)

    commit_prepared(fileset, prepared, owner=None, writer=spy)
    assert written == [fileset.config]


def test_profile_in_the_main_file_is_written_there(tmp_path, raw_config):
    main, files = _split(raw_config, (ENC,))
    main["web"]["pin_enabled"] = False
    paths = ConfigPaths(state_dir=tmp_path / "state", etc_dir=tmp_path / "etc")
    _write_set(paths.state_dir, main, files)
    before = _texts(paths)

    patch = {"profiles": {"midicraft-push": {"led_feedback": {"frame_interval_ms": 25}}}}
    apply_patch(paths, patch, owner=None, validate=_validate(paths))

    after = _texts(paths)
    assert {n for n in before if before[n] != after[n]} == {"config.toml"}
    assert load_config(paths.config).profiles["midicraft-push"].led_feedback.frame_interval_ms == 25


def test_patch_touching_profile_and_mapping_writes_profile_first(fileset):
    patch = {"logging": {"level": "DEBUG"}, "profiles": {ENC: {"led_feedback": {"frame_interval_ms": 25}}}}
    prepared = prepare_patch(fileset, patch, owner=None, validate=_validate(fileset))
    order: list[str] = []

    def spy(path, text, mode, owner):
        order.append(path.name)
        from ma2pi.config_store import _atomic_write

        _atomic_write(path, text, mode, owner)

    commit_prepared(fileset, prepared, owner=None, writer=spy)
    assert order == [f"{ENC}.toml", "config.toml"]
    assert load_config(fileset.config).profiles[ENC].led_feedback.frame_interval_ms == 25


def test_abort_between_two_files_leaves_every_file_readable_and_the_backup(fileset):
    before = _texts(fileset)
    patch = {"logging": {"level": "DEBUG"}, "profiles": {ENC: {"led_feedback": {"frame_interval_ms": 25}}}}
    prepared = prepare_patch(fileset, patch, owner=None, validate=_validate(fileset))
    from ma2pi.config_store import _atomic_write

    def writer(path, text, mode, owner):
        if path == fileset.config:
            raise OSError("Abbruch vor der Hauptdatei")
        _atomic_write(path, text, mode, owner)

    with pytest.raises(OSError):
        commit_prepared(fileset, prepared, owner=None, writer=writer)

    after = _texts(fileset)
    assert after["config.toml"] == before["config.toml"]
    for text in after.values():
        tomlkit.parse(text)
    assert after[f"profiles.d/{ENC}.toml"] != before[f"profiles.d/{ENC}.toml"]
    backup = next(item for item in list_backups(fileset) if not item["last_good"])
    assert backup["kind"] == "set"
    restored = prepare_restore(fileset, backup["id"])
    assert restored.files[fileset.config] == before["config.toml"]


def test_invalid_profile_file_at_start_is_reported_with_its_file_name(fileset):
    """A half-applied set must not start; the broken file is named."""

    path = fileset.config.parent / "profiles.d" / f"{ENC}.toml"
    document = tomlkit.parse(path.read_text(encoding="utf-8"))
    document["profile"]["control_groups"][0]["kind"] = "zauberstab"
    path.write_text(tomlkit.dumps(document), encoding="utf-8")
    with pytest.raises(ConfigError) as caught:
        load_config(fileset.config)
    assert str(caught.value).startswith(f"profiles.d/{ENC}.toml:profile.control_groups")


def test_validation_error_in_a_file_profile_is_located_and_writes_nothing(fileset):
    before = _texts(fileset)
    patch = {"profiles": {ENC: {"led_feedback": {"protocol": "gibt-es-nicht"}}}}
    with pytest.raises(ConfigError) as caught:
        apply_patch(fileset, patch, owner=None, validate=_validate(fileset))
    assert caught.value.file == f"profiles.d/{ENC}.toml"
    assert caught.value.path.startswith("profile.led_feedback")
    assert _texts(fileset) == before
    assert list_backups(fileset) == []


def test_layout_patch_goes_to_the_profile_file(fileset):
    patch = {"layouts": {ENC: {"profile": ENC, "columns": 6}}}
    apply_patch(fileset, patch, owner=None, validate=_validate(fileset))
    assert load_config(fileset.config).layouts[ENC].columns == 6
    text = (fileset.config.parent / "profiles.d" / f"{ENC}.toml").read_text(encoding="utf-8")
    assert "columns = 6" in text and "profile =" not in text.split("[layout]")[1]


def test_layout_of_another_profile_cannot_be_patched_into_a_file(fileset):
    with pytest.raises(ConfigError, match="gehört zum Profil"):
        prepare_patch(fileset, {"layouts": {ENC: {"profile": "midicraft-push"}}}, owner=None)


def test_deleting_a_file_profile_removes_its_file(fileset):
    patch = {
        "profiles": {"midicraft-push": None},
        "layouts": {"midicraft-push": None},
        "devices": {"midicraft-push": None},
        "mapping": {},
    }
    prepared = prepare_patch(fileset, patch, owner=None, validate=_validate(fileset))
    commit_prepared(fileset, prepared, owner=None)
    assert not (fileset.config.parent / "profiles.d" / "midicraft-push.toml").exists()
    assert (fileset.config.parent / "profiles.d" / f"{ENC}.toml").exists()


def test_set_restore_replaces_the_set_and_removes_surplus_files(fileset):
    entry = create_backup(fileset, owner=None)
    assert entry["kind"] == "set"
    saved = _texts(fileset)
    extra = fileset.config.parent / "profiles.d" / "zusatz.toml"
    extra.write_text('[profile]\nkeys = {}\n', encoding="utf-8")
    apply_patch(fileset, _bank_patch(fileset), owner=None, validate=_validate(fileset))

    prepared = prepare_restore(fileset, entry["id"])
    commit_prepared(fileset, prepared, owner=None)

    assert _texts(fileset) == saved
    assert not extra.exists()
    sets = [item for item in list_backups(fileset) if item["kind"] == "set"]
    assert len(sets) >= 3  # manual, before the patch, before the restore
    assert load_config(fileset.config).profile_files


def test_old_single_file_backup_activates_a_monolithic_config(fileset, raw_config, tmp_path):
    monolith = dict(raw_config)
    monolith["web"] = {**raw_config["web"], "pin_enabled": False}
    fileset.backups.mkdir(parents=True, exist_ok=True)
    (fileset.backups / "config-20260101-000000.toml").write_text(tomlkit.dumps(monolith), encoding="utf-8")
    files_before = {n: t for n, t in _texts(fileset).items() if n != "config.toml"}

    prepared = prepare_restore(fileset, "config-20260101-000000.toml")
    commit_prepared(fileset, prepared, owner=None)

    config = load_config(fileset.config)
    assert config.profiles_dir is None and config.profile_files == {}
    assert ENC in config.profiles
    assert {n: t for n, t in _texts(fileset).items() if n != "config.toml"} == files_before


def test_set_listing_and_file_listing_report_their_kind(tmp_path, raw_config):
    paths = ConfigPaths(state_dir=tmp_path / "state", etc_dir=tmp_path / "etc")
    paths.state_dir.mkdir()
    (paths.state_dir / "config.toml").write_text(tomlkit.dumps(raw_config), encoding="utf-8")
    entry = create_backup(paths, owner=None)
    assert entry["kind"] == "file" and entry["id"].endswith(".toml")
    assert list_backups(paths)[0]["kind"] == "file"


@pytest.mark.parametrize(
    "backup_id",
    [
        "../config.toml",
        "../state",
        "config-20260101-000000/../..",
        "last-good/../x",
        "config-20260101-000000",  # well-formed but missing
        "profiles.d",
        "",
        ".hidden",
        "config-1/x",
    ],
)
def test_backup_ids_cannot_leave_the_backup_directory(fileset, backup_id):
    with pytest.raises(BackupError):
        prepare_restore(fileset, backup_id)


def test_set_without_main_file_is_not_a_backup(fileset):
    (fileset.backups / "config-20260101-000000").mkdir(parents=True)
    with pytest.raises(BackupError, match="config.toml"):
        prepare_restore(fileset, "config-20260101-000000")


def test_rotation_counts_sets_not_files(tmp_path):
    directory = tmp_path / "backups"
    for number in range(5):
        backup = directory / f"config-20260101-00000{number}"
        (backup / "profiles.d").mkdir(parents=True)
        (backup / "config.toml").write_text("x", encoding="utf-8")
        for index in range(3):
            (backup / "profiles.d" / f"p{index}.toml").write_text("x", encoding="utf-8")
    (directory / "last-good").mkdir()
    rotate_backups(directory, keep=2)
    assert sorted(path.name for path in directory.iterdir()) == [
        "config-20260101-000003",
        "config-20260101-000004",
        "last-good",
    ]


def test_ensure_layout_sets_modes_and_owner_for_the_profile_directory(fileset, monkeypatch):
    directory = fileset.config.parent / "profiles.d"
    os.chmod(directory, 0o777)
    for entry in directory.glob("*.toml"):
        os.chmod(entry, 0o600)
    owned: list[Path] = []
    monkeypatch.setattr("ma2pi.config_store.paths._owner_ids", lambda user: (os.getuid(), os.getgid()))
    monkeypatch.setattr(os, "chown", lambda path, uid, gid: owned.append(Path(path)))

    ensure_layout(fileset, owner="ma2pi")

    assert stat.S_IMODE(directory.stat().st_mode) == 0o750
    for entry in directory.glob("*.toml"):
        assert stat.S_IMODE(entry.stat().st_mode) == 0o640
        assert entry in owned
    assert directory in owned


async def test_store_applies_a_bank_patch_into_the_profile_file(fileset):
    config = load_config(fileset.config)
    store = ConfigStore(config, MappingEngine(config, NullSink()), fileset, owner=None)
    before = _texts(fileset)

    applied = await store.apply(_bank_patch(fileset))

    after = _texts(fileset)
    assert {n for n in before if before[n] != after[n]} == {f"profiles.d/{ENC}.toml"}
    assert applied.profile_files and applied.profiles_dir == "profiles.d"
    assert store.generation == 1


async def test_store_restores_a_set(fileset):
    config = load_config(fileset.config)
    store = ConfigStore(config, MappingEngine(config, NullSink()), fileset, owner=None)
    entry = store.create_backup()
    saved = _texts(fileset)
    await store.apply(_bank_patch(fileset))
    restored = await store.restore(entry["id"])
    assert _texts(fileset) == saved
    assert restored.profiles[ENC].banks[1].notes == {}


def test_half_applied_set_does_not_start_and_names_the_file(fileset):
    """The profile file was replaced, the main file was not: the daemon must refuse."""

    path = fileset.config.parent / "profiles.d" / f"{ENC}.toml"
    document = tomlkit.parse(path.read_text(encoding="utf-8"))
    groups = document["profile"]["control_groups"]
    del groups[next(i for i, g in enumerate(groups) if g["prefix"] == "mc_encoder")]
    path.write_text(tomlkit.dumps(document), encoding="utf-8")

    with pytest.raises(ConfigError) as caught:
        load_config(fileset.config)

    assert str(caught.value).startswith(f"profiles.d/{ENC}.toml:profile.banks")
    assert "mc_encoder_1" in str(caught.value)
