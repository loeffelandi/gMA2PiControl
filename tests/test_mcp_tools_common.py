"""Read-only MCP tools: status, controls and hardkeys."""

from __future__ import annotations

import json
from pathlib import Path

from ma2pi.hardkeys import is_known
from ma2pi.mcp.context import ToolContext
from ma2pi.mcp.tools import common_tools
from ma2pi.web import create_app
from ma2pi.web.devices import device_summary


def _tools(config, **kwargs):
    defaults = {
        "dist_dir": Path("/nonexistent"),
        "status_provider": lambda: {
            "connected": True,
            "authenticated": True,
            "activity": {"log": [{"summary": "Taste fix · value 1"}]},
            "presence": {"cherry-g86": {"connected": True, "seen": True}},
        },
        "devices_provider": lambda: device_summary(config),
    }
    defaults.update(kwargs)
    ctx = ToolContext(create_app(config, **defaults))
    return {tool.name: tool for tool in common_tools(ctx)}


def test_common_tools_are_read_only(config):
    tools = common_tools(ToolContext(create_app(config, dist_dir=Path("/nonexistent"))))
    assert [tool.name for tool in tools] == ["ma2pi_status", "ma2pi_controls", "ma2pi_hardkeys"]
    assert all(tool.read_only for tool in tools)


async def test_status_has_connection_devices_activity_generation_and_switches(config):
    tools = _tools(config)
    payload = await tools["ma2pi_status"].handler({})
    assert payload["connected"] is True
    assert payload["authenticated"] is True
    assert payload["devices"][0]["name"] == "cherry-g86"
    assert payload["devices"][0]["connected"] is True
    assert payload["activity"][0]["summary"] == "Taste fix · value 1"
    assert payload["generation"] == 0
    assert payload["mcp"] == {"write": False, "allow_commands": False}


async def test_status_contains_no_secret_when_password_pin_and_token_are_set(make_config):
    token = "mcp-token-sixteen!"
    pin = "4242"
    leaked = "leaked-password-xyz"

    def mutate(data):
        data["mcp"] = {"write": True, "allow_commands": True, "token": token}
        data["web"]["pin_enabled"] = True
        data["web"]["pin"] = pin

    config = make_config(mutate)
    tools = _tools(
        config,
        status_provider=lambda: {
            "connected": False,
            "authenticated": False,
            "password": leaked,
            "pin": pin,
            "token": token,
            "activity": {"log": []},
            "presence": {},
        },
    )
    payload = await tools["ma2pi_status"].handler({})
    blob = json.dumps(payload)
    assert token not in blob
    assert pin not in blob
    assert leaked not in blob
    assert "password" not in blob.lower()
    assert payload["mcp"] == {"write": True, "allow_commands": True}


async def test_controls_button_ports_and_encoder_id(config):
    tools = _tools(config)
    payload = await tools["ma2pi_controls"].handler({})
    asl = next(device for device in payload["devices"] if device["name"] == "asl-mk2-e4b3")
    click = next(control for control in asl["controls"] if control["id"] == "asl_click_1")
    assert click["kind"] == "button"
    assert click["ports"] == ["held", "pressed", "released"]
    encoder = next(control for control in asl["controls"] if control["id"] == "encoder.1")
    assert encoder["kind"] == "relative-encoder"
    assert encoder["ports"] == ["delta"]
    assert encoder["encoder_id"] == 1
    midicraft = next(device for device in payload["devices"] if device["name"] == "midicraft-enc")
    assert midicraft["led_notes"]


async def test_controls_device_with_software_banks_and_bank_size(make_config):
    def mutate(data):
        data["mapping"].setdefault("device_banks", {}).setdefault("midicraft-enc", {}).update(
            software_banks=True, bank_size=5
        )

    config = make_config(mutate)
    tools = _tools(config)
    payload = await tools["ma2pi_controls"].handler({})
    enc = next(device for device in payload["devices"] if device["name"] == "midicraft-enc")
    assert enc["profile"] == "midicraft-enc"
    assert enc["bank_size"] == 5
    assert enc["software_banks"] is True
    assert {bank["number"] for bank in enc["banks"]}


async def test_hardkeys_cover_known_names_and_omit_unknown(config):
    tools = _tools(config)
    payload = await tools["ma2pi_hardkeys"].handler({})
    names = set(payload["names"]) | set(payload["aliases"])
    assert "GO_PLUS" in names
    assert "Go +" in names
    assert is_known("GO_PLUS")
    assert is_known("Go +")
    assert "NOT_A_HARDKEY" not in names
    assert not is_known("NOT_A_HARDKEY")
