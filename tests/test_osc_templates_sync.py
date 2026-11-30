"""The web templates and the Python templates stay the same list."""

from __future__ import annotations

import json
from pathlib import Path

from ma2pi.osc.templates import apply_template

_GOLDEN = (
    Path(__file__).resolve().parents[1] / "web" / "src" / "lib" / "oscTemplates.golden.json"
)


def test_python_templates_match_the_web_golden():
    golden = json.loads(_GOLDEN.read_text(encoding="utf-8"))
    for name in ("qlab", "cue", "command"):
        assert apply_template(name, page="1", exec="1") == golden[name]
