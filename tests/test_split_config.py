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
def monolith(tmp_path, raw_config):
    """The shipped configuration as one monolithic file (all profiles written out)."""

    import tomlkit

    path = tmp_path / "state" / "config.toml"
    path.parent.mkdir()
    path.write_text(tomlkit.dumps(raw_config), encoding="utf-8")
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
    # Layouts keyed differently from their profile (cherry, asl) stay in the main file.
    assert len(monolith.read_text(encoding="utf-8").splitlines()) < len(original.splitlines()) * 0.6
    assert result.backup and (monolith.parent / "backups" / result.backup).read_text(encoding="utf-8") == original


COMMENTED = """\
# Kopf der Datei
schema_version = 1

[ma2]
host = "10.0.0.5"
port = 80
path = "/?ma=1"
username = "svt"
password_env = "X"   # Passwort aus der Umgebung
hardkey_transport = "native"

[devices.d]
vendor_id = 1
product_id = 2
name_contains = "X"
profile = "p"

# Profil p: Tasten
[profiles.p.keys]
KEY_F1 = "fix"  # F1

# Layout-Kopf
[layouts.p]
profile = "p"   # Zugehörigkeit
columns = 2
# erste Zeile
[[layouts.p.rows]]
cells = [{ control = "fix", label = "Fix" }]

# Mapping-Kopf
[mapping.keys]
fix = { hardkey = "Fix" }
"""


def test_comments_survive_the_split(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(COMMENTED, encoding="utf-8")
    result = split_config(load_config(path), owner=None)
    assert result.changed and result.profiles == ("p",)

    main = path.read_text(encoding="utf-8")
    profile = (tmp_path / "profiles.d" / "p.toml").read_text(encoding="utf-8")
    assert "# Kopf der Datei" in main and "# Passwort aus der Umgebung" in main and "# Mapping-Kopf" in main
    assert "# Profil p: Tasten" in profile and "# F1" in profile
    assert "# Layout-Kopf" in profile and "# erste Zeile" in profile
    assert "# Zugehörigkeit" not in profile and "profile =" not in profile.split("[layout]")[1]
    assert "[profiles" not in main and "[layouts" not in main
    assert "[profile.keys]" in profile and "[layout]" in profile and "[[layout.rows]]" in profile
    assert load_config(path).layouts["p"].columns == 2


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
