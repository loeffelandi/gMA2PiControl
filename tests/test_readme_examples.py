"""The configuration examples in the README must load."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from ma2pi.config import load_config
from ma2pi.config.profiles.files import check_profiles_dir

ROOT = Path(__file__).resolve().parents[1]
MARKER = re.compile(
    r"<!-- check-config: (?P<kind>main|graph|profile-file(?: (?P<name>[\w.-]+))?) -->\n```toml\n(?P<body>.*?)```",
    re.S,
)


def _examples() -> list[tuple[str, str | None, str]]:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    return [
        (m.group("kind").split()[0], m.group("name"), m.group("body"))
        for m in MARKER.finditer(text)
    ]


def test_the_readme_marks_its_examples():
    kinds = {kind for kind, _, _ in _examples()}
    assert kinds == {"main", "profile-file", "graph"}


@pytest.mark.parametrize("kind,name,body", _examples())
def test_example_loads(tmp_path, kind, name, body):
    from .conftest import copy_shipped_config

    config = tmp_path / "config.toml"
    copy_shipped_config(config)
    if kind == "graph":
        scenario = config.parent / "scenarios.d" / "standard.toml"
        target = scenario if scenario.is_file() else config
        text = target.read_text(encoding="utf-8")
        target.write_text(text.rstrip() + "\n\n" + body, encoding="utf-8")
        loaded = load_config(config)
        assert loaded.graph.standard_scenarios == "on"
        assert set(loaded.graphs["layers"].nodes) == {"key", "layer", "switch", "first", "second"}
        return
    if kind == "main":
        value = __import__("tomllib").loads(body)["profiles_dir"]
        assert check_profiles_dir(value) == "profiles.d"
        return
    (tmp_path / "profiles.d" / name).write_text(body, encoding="utf-8")
    loaded = load_config(config)
    profile = name.removesuffix(".toml")
    assert profile in loaded.profiles and profile in loaded.layouts
    assert len(loaded.profiles[profile].banks) == 16
    assert len(loaded.profiles[profile].controls) == 15
