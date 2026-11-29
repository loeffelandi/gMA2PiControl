"""``install_scenario_files``: copy shipped scenario files, never overwrite."""

from __future__ import annotations

from pathlib import Path

from ma2pi.config_store import ConfigPaths, install_scenario_files
from ma2pi.config_store.scenarios import packaged_standard


def _paths(tmp_path: Path, config: str) -> ConfigPaths:
    paths = ConfigPaths(state_dir=tmp_path / "state", etc_dir=tmp_path / "etc")
    paths.state_dir.mkdir()
    paths.config.write_text(config, encoding="utf-8")
    return paths


def _shipped(tmp_path: Path) -> Path:
    source = tmp_path / "repo" / "scenarios.d"
    source.mkdir(parents=True)
    (source / "standard.toml").write_text(
        '[scenario]\ntitle = "Standard"\n', encoding="utf-8"
    )
    (source / "show.toml").write_text('[scenario]\ntitle = "Show"\n', encoding="utf-8")
    return source


def test_fresh_directory_gets_every_shipped_file(tmp_path):
    paths = _paths(tmp_path, 'schema_version = 1\nscenarios_dir = "scenarios.d"\n')
    copied, kept = install_scenario_files(paths, _shipped(tmp_path), owner=None)
    assert copied == ["show.toml", "standard.toml"] and kept == []
    assert (paths.state_dir / "scenarios.d" / "standard.toml").read_text(
        encoding="utf-8"
    ) == ('[scenario]\ntitle = "Standard"\n')


def test_second_run_and_existing_files_stay_untouched(tmp_path):
    paths = _paths(tmp_path, 'schema_version = 1\nscenarios_dir = "scenarios.d"\n')
    directory = paths.state_dir / "scenarios.d"
    directory.mkdir()
    learned = directory / "standard.toml"
    learned.write_text('[scenario]\ntitle = "Bearbeitet"\n', encoding="utf-8")
    source = _shipped(tmp_path)

    first = install_scenario_files(paths, source, owner=None)
    snapshot = {p.name: p.read_bytes() for p in directory.iterdir()}
    second = install_scenario_files(paths, source, owner=None)

    assert first == (["show.toml"], ["standard.toml"])
    assert second == ([], ["show.toml", "standard.toml"])
    assert learned.read_text(encoding="utf-8") == '[scenario]\ntitle = "Bearbeitet"\n'
    assert {p.name: p.read_bytes() for p in directory.iterdir()} == snapshot


def test_monolithic_configuration_gets_no_scenario_directory(tmp_path):
    paths = _paths(tmp_path, "schema_version = 1\n")
    assert install_scenario_files(paths, _shipped(tmp_path), owner=None) is None
    assert not (paths.state_dir / "scenarios.d").exists()


def test_missing_source_directory_is_not_an_error(tmp_path):
    paths = _paths(tmp_path, 'schema_version = 1\nscenarios_dir = "scenarios.d"\n')
    assert install_scenario_files(paths, tmp_path / "nowhere", owner=None) is None


def test_packaged_standard_matches_the_shipped_file():
    shipped = Path(__file__).resolve().parents[1] / "scenarios.d" / "standard.toml"
    assert packaged_standard() == shipped.read_text(encoding="utf-8")
