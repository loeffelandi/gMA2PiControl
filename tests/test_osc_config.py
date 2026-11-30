"""``[osc]`` config parsing and route templates."""

from __future__ import annotations

from pathlib import Path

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
    with pytest.raises(ConfigError, match="osc.msc.mode"):
        make_config(lambda data: data.__setitem__("osc", {"msc": {"mode": "addresses"}}))


def test_output_addresses_mode_is_accepted(make_config):
    config = make_config(lambda data: data.__setitem__("osc", {"out": {"mode": "addresses"}}))
    assert config.osc.out.mode == "addresses"


def test_unknown_protocol_is_rejected(make_config):
    with pytest.raises(ConfigError, match="osc.msc.protocols"):
        make_config(
            lambda data: data.__setitem__(
                "osc",
                {"msc": {"protocols": ["resolume"]}},
            )
        )


def test_msc_address_defaults_when_keys_are_missing(make_config):
    config = make_config(lambda data: data.__setitem__("osc", {"msc": {"enabled": True}}))
    assert config.osc.msc.send == "all"
    assert config.osc.msc.device == 0
    assert config.osc.msc.group == 1
    assert config.osc.out.device == 0
    assert config.osc.out.group == 1


def test_msc_address_rejects_device_group_and_send(make_config):
    with pytest.raises(ConfigError, match="osc.msc.device"):
        make_config(lambda data: data.__setitem__("osc", {"msc": {"device": 112}}))
    with pytest.raises(ConfigError, match="osc.msc.group"):
        make_config(lambda data: data.__setitem__("osc", {"msc": {"group": 0}}))
    with pytest.raises(ConfigError, match="osc.msc.send"):
        make_config(lambda data: data.__setitem__("osc", {"msc": {"send": "broadcast"}}))
    with pytest.raises(ConfigError, match="osc.out.device"):
        make_config(lambda data: data.__setitem__("osc", {"out": {"device": 112}}))
    with pytest.raises(ConfigError, match="osc.out.group"):
        make_config(lambda data: data.__setitem__("osc", {"out": {"group": 0}}))


def test_osc_out_defaults_when_section_is_missing(make_config):
    config = make_config()
    out = config.osc.out
    assert out.enabled is False
    assert out.port == 6005
    assert out.mode == "cue"
    assert out.protocols == ()
    assert out.targets == ()
    assert out.messages == ()
    assert out.device == 0
    assert out.group == 1


def test_osc_out_rejects_listen_port_outside_msc_range(make_config):
    with pytest.raises(ConfigError, match="osc.out.port"):
        make_config(lambda data: data.__setitem__("osc", {"out": {"port": 53000}}))


def test_osc_out_accepts_broadcast_target(make_config):
    config = make_config(
        lambda data: data.__setitem__(
            "osc",
            {"out": {"targets": [{"host": "255.255.255.255", "port": 53000}]}},
        )
    )
    assert config.osc.out.targets[0].host == "255.255.255.255"
    assert config.osc.out.targets[0].port == 53000


def test_osc_out_reads_executor_in_console_order(make_config):
    config = make_config(
        lambda data: data.__setitem__(
            "osc",
            {"out": {"messages": [{"executor": "11.2", "address": "/panic"}]}},
        )
    )
    message = config.osc.out.messages[0]
    assert message.page == "11"
    assert message.exec == "2"
    assert message.address == "/panic"


def test_osc_out_rejects_duplicate_executor(make_config):
    with pytest.raises(ConfigError, match="ist doppelt"):
        make_config(
            lambda data: data.__setitem__(
                "osc",
                {
                    "out": {
                        "messages": [
                            {"executor": "11.2", "address": "/panic"},
                            {"executor": "11.2", "address": "/go"},
                        ]
                    }
                },
            )
        )


def test_osc_out_rejects_address_without_slash(make_config):
    with pytest.raises(ConfigError, match="osc.out.messages\\[0\\].address"):
        make_config(
            lambda data: data.__setitem__(
                "osc",
                {"out": {"messages": [{"executor": "11.2", "address": "panic"}]}},
            )
        )


def test_osc_out_rejects_unknown_key(make_config):
    with pytest.raises(ConfigError, match="osc.out"):
        make_config(lambda data: data.__setitem__("osc", {"out": {"broadcast": True}}))


def test_configuration_doc_lists_msc_address_keys():
    text = Path("docs/configuration.md").read_text(encoding="utf-8")
    inbound = text[text.index("### `[osc]`") : text.index("### `[osc.out]`")]
    for key in ("msc.send", "msc.device", "msc.group", "7F", "00", "6F", "70", "7E"):
        assert key in inbound
    outbound = text[text.index("### `[osc.out]`") : text.index("### `[reconnect]`")]
    for key in ("device", "group", "7F", "00", "6F", "70", "7E"):
        assert key in outbound


def test_configuration_doc_lists_osc_out_keys():
    text = Path("docs/configuration.md").read_text(encoding="utf-8")
    start = text.index("### `[osc.out]`")
    section = text[start : text.index("### `[reconnect]`")]
    for key in (
        "enabled",
        "port",
        "mode",
        "protocols",
        "targets",
        "messages",
        "6005",
        "Executor 11.2",
        "255.255.255.255",
    ):
        assert key in section


def test_osc_command_route_requires_text(make_config):
    with pytest.raises(ConfigError, match="osc.routes\\[0\\].text"):
        make_config(
            lambda data: data.__setitem__(
                "osc",
                {"routes": [{"match": "/cmd", "via": "command"}]},
            )
        )
