"""``install_profile_files``: copy shipped profile files, never overwrite."""

from __future__ import annotations

from pathlib import Path

from ma2pi.config_store import ConfigPaths, install_profile_files


def _paths(tmp_path: Path, config: str) -> ConfigPaths:
    paths = ConfigPaths(state_dir=tmp_path / "state", etc_dir=tmp_path / "etc")
    paths.state_dir.mkdir()
    paths.config.write_text(config, encoding="utf-8")
    return paths


def _shipped(tmp_path: Path) -> Path:
    source = tmp_path / "repo" / "profiles.d"
    source.mkdir(parents=True)
    (source / "a.toml").write_text("[profile]\n# neu a\n", encoding="utf-8")
    (source / "b.toml").write_text("[profile]\n# neu b\n", encoding="utf-8")
    return source


def test_fresh_directory_gets_every_shipped_file(tmp_path):
    paths = _paths(tmp_path, 'schema_version = 1\nprofiles_dir = "profiles.d"\n')
    copied, kept = install_profile_files(paths, _shipped(tmp_path), owner=None)
    assert copied == ["a.toml", "b.toml"] and kept == []
    assert (paths.state_dir / "profiles.d" / "a.toml").read_text(encoding="utf-8") == "[profile]\n# neu a\n"


def test_second_run_and_existing_files_stay_untouched(tmp_path):
    paths = _paths(tmp_path, 'schema_version = 1\nprofiles_dir = "profiles.d"\n')
    directory = paths.state_dir / "profiles.d"
    directory.mkdir()
    learned = directory / "a.toml"
    learned.write_text("[profile]\n# gelernte Noten\n", encoding="utf-8")
    source = _shipped(tmp_path)

    first = install_profile_files(paths, source, owner=None)
    snapshot = {p.name: p.read_bytes() for p in directory.iterdir()}
    second = install_profile_files(paths, source, owner=None)

    assert first == (["b.toml"], ["a.toml"])
    assert second == ([], ["a.toml", "b.toml"])
    assert learned.read_text(encoding="utf-8") == "[profile]\n# gelernte Noten\n"
    assert {p.name: p.read_bytes() for p in directory.iterdir()} == snapshot


def test_monolithic_configuration_gets_no_profile_directory(tmp_path):
    paths = _paths(tmp_path, "schema_version = 1\n")
    assert install_profile_files(paths, _shipped(tmp_path), owner=None) is None
    assert not (paths.state_dir / "profiles.d").exists()


def test_missing_source_directory_is_not_an_error(tmp_path):
    paths = _paths(tmp_path, 'schema_version = 1\nprofiles_dir = "profiles.d"\n')
    assert install_profile_files(paths, tmp_path / "nowhere", owner=None) is None
