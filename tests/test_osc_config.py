"""``[osc]`` config parsing and route templates."""

from __future__ import annotations

import pytest

from ma2pi.config import ConfigError
from ma2pi.osc.templates import TEMPLATE_IDS, apply_template, list_templates


def test_qlab_template_contains_expected_routes():
    routes = apply_template("qlab", page="1", exec="5")
    matches = {row["match"] for row in routes}
    for suffix in ("start", "stop", "pause", "resume"):
        assert f"/cue/{{cue}}/{suffix}" in matches
        assert f"/workspace/*/cue/{{cue}}/{suffix}" in matches
    assert "/panic" in matches
    assert "/workspace/*/panic" in matches
    start = next(row for row in routes if row["match"] == "/cue/{cue}/start")
    assert start["via"] == "msc"
    assert start["command"] == "go"
    assert start["page"] == "1"
    assert start["exec"] == "5"
    pause = next(row for row in routes if row["match"] == "/cue/{cue}/pause")
    assert pause["command"] == "stop"


def test_templates_exclude_media_server_names():
    labels = " ".join(item["label"].lower() for item in list_templates())
    ids = " ".join(TEMPLATE_IDS)
    for name in ("pixera", "disguise", "resolume"):
        assert name not in labels
        assert name not in ids


def test_cue_and_command_templates():
    cue = apply_template("cue", page="2", exec="3")
    assert {row["match"] for row in cue} == {
        "/cue/{cue}/go",
        "/cue/{cue}/stop",
        "/cue/{cue}/off",
    }
    command = apply_template("command")
    assert command == [{"match": "/cmd", "via": "command", "text": "$1"}]


def test_unknown_template_raises():
    with pytest.raises(ValueError, match="unbekannte Vorlage"):
        apply_template("pixera")


def test_qlab_protocol_accepts_exec_page(make_config):
    config = make_config(
        lambda data: data.__setitem__(
            "osc",
            {"msc": {"protocols": ["qlab", "cue"], "page": 1, "exec": "5"}},
        )
    )
    assert config.osc.msc.protocols == ("qlab", "cue")
    assert config.osc.msc.page == "1"
    assert config.osc.msc.exec == "5"


def test_unknown_msc_mode_is_rejected(make_config):
    with pytest.raises(ConfigError, match="osc.msc.mode"):
        make_config(lambda data: data.__setitem__("osc", {"msc": {"mode": "broadcast"}}))


def test_unknown_protocol_is_rejected(make_config):
    with pytest.raises(ConfigError, match="osc.msc.protocols"):
        make_config(
            lambda data: data.__setitem__(
                "osc",
                {"msc": {"protocols": ["resolume"]}},
            )
        )


def test_osc_command_route_requires_text(make_config):
    with pytest.raises(ConfigError, match="osc.routes\\[0\\].text"):
        make_config(
            lambda data: data.__setitem__(
                "osc",
                {"routes": [{"match": "/cmd", "via": "command"}]},
            )
        )
