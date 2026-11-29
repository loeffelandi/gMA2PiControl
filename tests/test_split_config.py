"""``--split-config`` against the shipped monolithic ``config.toml``."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from ma2pi.cli import main
from ma2pi.config import ConfigError, load_config
from ma2pi.split_config import split_config
from ma2pi.web.serialize import redacted_config

ROOT = Path(__file__).resolve().parents[1]


def _view(config) -> dict:
    return json.loads(json.dumps(redacted_config(config)))


@pytest.fixture
def monolith(tmp_path):
    path = tmp_path / "state" / "config.toml"
    path.parent.mkdir()
    shutil.copy(ROOT / "config.toml", path)
    return path


def _comment_lines(text: str) -> list[str]:
    return sorted(line.strip() for line in text.splitlines() if line.strip().startswith("#"))


def test_split_creates_one_file_per_profile_and_keeps_the_merged_view(monolith):
    before = load_config(monolith)
    original = monolith.read_text(encoding="utf-8")

    result = split_config(before, owner=None)

    after = load_config(monolith)
    assert result.changed and set(result.profiles) == set(before.profiles)
    assert after.profiles_dir == "profiles.d"
    assert {p.name for p in (monolith.parent / "profiles.d").glob("*.toml")} == {f"{n}.toml" for n in before.profiles}
    assert _view(after) == _view(before)
    assert after.profiles == before.profiles and after.layouts == before.layouts
    assert len(monolith.read_text(encoding="utf-8").splitlines()) < len(original.splitlines()) // 3
    assert result.backup and (monolith.parent / "backups" / result.backup).read_text(encoding="utf-8") == original


def test_comments_survive_the_split(monolith):
    original = _comment_lines(monolith.read_text(encoding="utf-8"))
    split_config(load_config(monolith), owner=None)
    combined = _comment_lines(monolith.read_text(encoding="utf-8"))
    for entry in (monolith.parent / "profiles.d").glob("*.toml"):
        combined += _comment_lines(entry.read_text(encoding="utf-8"))
    kept = sorted(combined)
    # The profiles_dir remark is new; nothing else may disappear.
    missing = [line for line in original if line not in kept]
    assert missing == []


def test_second_call_changes_nothing(monolith):
    split_config(load_config(monolith), owner=None)
    snapshot = {p: p.read_bytes() for p in monolith.parent.rglob("*") if p.is_file()}
    again = split_config(load_config(monolith), owner=None)
    assert again.changed is False
    assert {p: p.read_bytes() for p in monolith.parent.rglob("*") if p.is_file()} == snapshot


def test_failing_validation_keeps_the_original(monolith, monkeypatch):
    original = monolith.read_bytes()
    monkeypatch.setattr("ma2pi.split_config._view", lambda config: str(id(config)))
    with pytest.raises(ConfigError, match="verändern"):
        split_config(load_config(monolith), owner=None)
    assert monolith.read_bytes() == original
    assert not (monolith.parent / "profiles.d").exists()
    assert not (monolith.parent / "backups").exists()


def test_layout_with_a_foreign_key_stays_in_the_main_file(monolith):
    text = monolith.read_text(encoding="utf-8")
    monolith.write_text(text.replace("layouts.midicraft-enc", "layouts.enc-ansicht"), encoding="utf-8")
    before = load_config(monolith)
    split_config(before, owner=None)
    after = load_config(monolith)
    assert "enc-ansicht" in monolith.read_text(encoding="utf-8")
    assert "[layout" not in (monolith.parent / "profiles.d" / "midicraft-enc.toml").read_text(encoding="utf-8")
    assert _view(after) == _view(before)


def test_cli_reports_and_is_idempotent(monolith, capsys):
    assert main(["--config", str(monolith), "--split-config"]) == 0
    assert "Aufgeteilt" in capsys.readouterr().out
    assert main(["--config", str(monolith), "--check-config"]) == 0
    assert "Profildateien geladen" in capsys.readouterr().out
    assert main(["--config", str(monolith), "--split-config"]) == 0
    assert "Nichts zu tun" in capsys.readouterr().out
