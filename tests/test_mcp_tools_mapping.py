"""MCP mapping tools: read, check, assign and clear control assignments."""

from __future__ import annotations

import logging

import pytest

from ma2pi.mcp.protocol import ToolError
from ma2pi.mcp.tools import mapping_tools
from ma2pi.web.keys import BUS_KEY

from .mcp_helpers import context, make_store, start_client

ENC = "midicraft-enc"
BANKS = {"mapping": {"device_banks": {ENC: {"bank_size": 5}}}}
EXEC_1 = {"mapping": {"playbacks": {"mc_click_1": {"page": 1, "executor": 1, "kind": "button", "button": 1}}}}


async def _tools(tmp_path, *, bare: bool):
    store = make_store(tmp_path)
    if bare:  # the shipped config maps every Midicraft control; start without those targets
        await store.apply({"mapping": {"playbacks": {name: None for name in store.config.mapping.playbacks}}})
    client = await start_client(store)
    return client, store, {tool.name: tool for tool in mapping_tools(context(client))}


@pytest.fixture
async def setup(tmp_path):
    client, store, tools = await _tools(tmp_path, bare=True)
    yield client, store, tools
    await client.close()


@pytest.fixture
async def shipped(tmp_path):
    client, store, tools = await _tools(tmp_path, bare=False)
    yield client, store, tools
    await client.close()


async def _enable(store, **mcp):
    await store.apply({"mcp": {"write": True, **mcp}})


def _args(**extra):
    return {"device": ENC, "control": "mc_click_2", "scope": "global", **extra}


def _row(payload, control):
    return next(row for row in payload["controls"] if row["control"] == control)


async def _raises(tool, arguments, *needles):
    with pytest.raises(ToolError) as raised:
        await tool.handler(arguments)
    for needle in needles:
        assert needle in str(raised.value)


def test_tools_in_fixed_order_with_read_only_flags(setup):
    _, _, tools = setup
    assert list(tools) == ["mapping_get", "mapping_validate", "mapping_assign", "mapping_clear"]
    assert [tool.read_only for tool in tools.values()] == [True, True, False, False]


# ---------------------------------------------------------------------------
# mapping_get


async def test_get_lists_every_control_with_generation_and_bank_size(setup):
    _, store, tools = setup
    payload = await tools["mapping_get"].handler({"device": ENC})
    assert payload["generation"] == store.generation
    assert payload["bank"] == 1
    assert payload["bank_size"] == 5
    controls = [row["control"] for row in payload["controls"]]
    assert "mc_click_1" in controls and "mc_fader_1" in controls and "mc_encoder_1" in controls
    unmapped = _row(payload, "mc_row1_1")
    assert unmapped["assignment"] == {"action": "none"}
    assert unmapped["source"] == "default" and unmapped["source_label"] == "Default"


async def test_get_reads_the_shipped_targets_with_bank_offsets(shipped):
    _, store, tools = shipped
    await store.apply(BANKS)
    bank1 = await tools["mapping_get"].handler({"device": ENC, "bank": 1, "control": "mc_fader_1"})
    bank3 = await tools["mapping_get"].handler({"device": ENC, "bank": 3, "control": "mc_fader_1"})
    assert bank1["controls"][0]["assignment"]["executor"] == 1
    assert bank3["controls"][0]["assignment"]["executor"] == 11
    assert bank3["controls"][0]["assignment"]["page"] == "current"


async def test_get_inherited_executor_gets_the_bank_offset(setup):
    _, store, tools = setup
    await store.apply({"mapping": {**BANKS["mapping"], **EXEC_1["mapping"]}})
    payload = await tools["mapping_get"].handler({"device": ENC, "bank": 2, "control": "mc_click_1"})
    [row] = payload["controls"]
    assert row["assignment"] == {
        "action": "executor",
        "page": 1,
        "executor": 6,
        "target": "button",
        "button": 1,
        "accelerated": False,
        "transport": None,
    }
    assert (row["source"], row["offset"]) == ("inherited-offset", 5)
    assert row["source_label"] == "geerbt mit Bank-Offset"
    assert row["bank_entry"] is False and row["global_entry"] is True


async def test_get_explicit_bank_entry(setup):
    _, store, tools = setup
    await store.apply(
        {"mapping": {"device_banks": {ENC: {"bank_size": 5, "2": {"keys": {"mc_click_2": {"hardkey": "PAUSE"}}}}}}}
    )
    payload = await tools["mapping_get"].handler({"device": ENC, "bank": 2, "control": "mc_click_2"})
    [row] = payload["controls"]
    assert row["assignment"] == {"action": "hardkey", "hardkey": "PAUSE"}
    assert row["source"] == "explicit-layer" and row["bank_entry"] is True
    other = await tools["mapping_get"].handler({"device": ENC, "bank": 3, "control": "mc_click_2"})
    assert other["controls"][0]["assignment"] == {"action": "none"}


async def test_get_reports_a_priority_conflict(setup):
    _, store, tools = setup
    await store.apply(
        {
            "mapping": {
                **EXEC_1["mapping"],
                "device_banks": {ENC: {"bank_size": 5, "2": {"keys": {"mc_click_1": {"hardkey": "PAUSE"}}}}},
            }
        }
    )
    payload = await tools["mapping_get"].handler({"device": ENC, "bank": 2, "control": "mc_click_1"})
    conflict = payload["controls"][0]["conflict"]
    assert conflict["winner"] == "layer-key" and conflict["shadowed"] == ["playback"]
    assert "Vorrang" in conflict["explanation"]


async def test_get_attribute_encoder_uses_its_encoder_id(setup):
    _, _, tools = setup
    payload = await tools["mapping_get"].handler({"device": "asl-mk2-e4b3", "control": "encoder.2"})
    [row] = payload["controls"]
    assert row["encoder_id"] == 2
    assert row["assignment"]["action"] == "encoder" and row["assignment"]["slot"] == 2


async def test_get_unknown_device_and_control_name_the_known_ones(setup):
    _, _, tools = setup
    await _raises(tools["mapping_get"], {"device": "nope"}, "nope", ENC)
    await _raises(tools["mapping_get"], {"device": ENC, "control": "nope"}, "nope", "mc_click_1")
    await _raises(tools["mapping_get"], {"device": ENC, "bank": 0}, "bank")


# ---------------------------------------------------------------------------
# mapping_validate


async def test_validate_previews_without_writing(setup):
    _, store, tools = setup
    generation = store.generation
    arguments = _args(control="mc_click_3", action="executor", page=1, executor=5, button=1)
    payload = await tools["mapping_validate"].handler(arguments)
    assert payload["valid"] is True
    assert payload["before"]["assignment"] == {"action": "none"}
    assert payload["replaces_entry"] is False
    assert payload["after"]["assignment"]["executor"] == 5
    assert payload["patch"]["mapping"]["playbacks"]["mc_click_3"]["executor"] == 5
    assert "mc_click_3" not in store.config.mapping.playbacks
    assert store.generation == generation


async def test_validate_names_the_replaced_assignment(setup):
    _, store, tools = setup
    await store.apply(EXEC_1)
    payload = await tools["mapping_validate"].handler(
        _args(control="mc_click_1", action="hardkey", hardkey="PAUSE")
    )
    assert payload["replaces_entry"] is True
    assert payload["before"]["assignment"]["action"] == "executor"
    assert payload["after"]["assignment"] == {"action": "hardkey", "hardkey": "PAUSE"}


async def test_validate_names_banks_that_hide_a_global_write(setup):
    _, store, tools = setup
    await store.apply(
        {"mapping": {"device_banks": {ENC: {"bank_size": 5, "3": {"keys": {"mc_click_2": {"hardkey": "BLIND"}}}}}}}
    )
    arguments = _args(action="hardkey", hardkey="PAUSE")
    payload = await tools["mapping_validate"].handler(arguments)
    assert payload["hidden_by_banks"] == [3]
    assert any("Bank 3" in note for note in payload["notes"])
    replaced = await tools["mapping_validate"].handler({**arguments, "replace_override_in": 3})
    assert replaced["hidden_by_banks"] == []
    bank_write = await tools["mapping_validate"].handler({**arguments, "scope": "bank", "bank": 3})
    assert bank_write["hidden_by_banks"] == []


async def test_validate_rejects_with_the_field(setup):
    _, _, tools = setup
    validate = tools["mapping_validate"]
    await _raises(validate, _args(action="encoder", slot=1), "control")  # not an attribute encoder
    await _raises(validate, _args(action="executor", page=1, executor=0), "executor")
    await _raises(validate, _args(action="executor", page=1, executor="x"), "executor")
    await _raises(validate, _args(action="executor", page=0, executor=1), "page")
    await _raises(validate, _args(action="hardkey"), "hardkey")
    await _raises(validate, _args(action="screen", screen="two"), "screen")
    await _raises(validate, _args(action="fly"), "action")
    await _raises(validate, _args(action="modifier", scope="bank", bank=2, hardkey="SHIFT"), "scope")
    await _raises(validate, _args(action="hardkey", hardkey="PAUSE", scope="bank"), "bank")
    await _raises(validate, _args(action="hardkey", hardkey="PAUSE", bank=2), "bank")
    await _raises(validate, _args(action="hardkey", hardkey="PAUSE", scope="bank", bank=2, replace_override_in=2), "replace_override_in")
    await _raises(validate, {**_args(action="hardkey", hardkey="PAUSE"), "scope": "x"}, "scope")


async def test_validate_names_the_encoder_field_of_a_screen_encoder(setup):
    _, _, tools = setup
    await _raises(
        tools["mapping_validate"],
        {"device": "asl-mk2-e4b3", "control": "encoder.2", "scope": "global", "action": "encoder", "slot": 2, "screen_encoder": 3},
        "screen_encoder",
    )


async def test_validate_rejects_an_unknown_hardkey_from_the_config_check(setup):
    _, _, tools = setup
    await _raises(tools["mapping_validate"], _args(action="hardkey", hardkey="NOT-A-KEY"), "Ungültig")


async def test_validate_reports_a_command_and_the_switch_it_needs(setup):
    _, _, tools = setup
    payload = await tools["mapping_validate"].handler(_args(action="command", command="Go Exec 1.1"))
    assert payload["valid"] is True
    assert any("mcp.allow_commands" in note for note in payload["notes"])
    assert any("mcp.write" in note for note in payload["notes"])


# ---------------------------------------------------------------------------
# mapping_assign


async def test_assign_is_refused_while_write_is_off(setup):
    _, store, tools = setup
    generation = store.generation
    await _raises(
        tools["mapping_assign"],
        _args(action="hardkey", hardkey="PAUSE", expected_generation=store.generation),
        "mcp.write",
    )
    assert store.generation == generation


async def test_assign_needs_the_current_generation(setup):
    _, store, tools = setup
    await _enable(store)
    arguments = _args(action="hardkey", hardkey="PAUSE")
    await _raises(tools["mapping_assign"], arguments, "expected_generation")
    await _raises(tools["mapping_assign"], {**arguments, "expected_generation": 0}, "Veraltet", str(store.generation))
    assert "mc_click_2" not in store.config.mapping.keys


async def test_assign_hardkey_global_writes_only_the_hardkey(setup):
    client, store, tools = setup
    await _enable(store)
    events = client.app[BUS_KEY].subscribe()
    result = await tools["mapping_assign"].handler(
        _args(action="hardkey", hardkey="PAUSE", expected_generation=store.generation)
    )
    entry = store.config.mapping.keys["mc_click_2"]
    assert (entry.hardkey, entry.command, entry.screen, entry.encoder_press) == ("PAUSE", None, None, None)
    assert result["saved"] is True and result["generation"] == store.generation
    assert result["now"]["assignment"] == {"action": "hardkey", "hardkey": "PAUSE"}
    assert events.get_nowait() == {"type": "config", "data": {"generation": store.generation}}


async def test_assign_in_one_bank_leaves_the_global_entry(setup):
    _, store, tools = setup
    await store.apply({"mapping": {**BANKS["mapping"], "keys": {"mc_click_2": {"hardkey": "BLIND"}}}})
    await _enable(store)
    result = await tools["mapping_assign"].handler(
        _args(scope="bank", bank=2, action="hardkey", hardkey="PAUSE", expected_generation=store.generation)
    )
    assert store.config.mapping.keys["mc_click_2"].hardkey == "BLIND"
    layer = store.config.mapping.device_banks[ENC].banks[2]
    assert layer.keys["mc_click_2"].hardkey == "PAUSE"
    assert result["scope"] == {"type": "bank", "bank": 2}


async def test_assign_fader_target_with_acceleration(setup):
    _, store, tools = setup
    await _enable(store)
    await tools["mapping_assign"].handler(
        _args(
            control="mc_encoder_1",
            action="executor",
            page="current",
            executor=3,
            target="fader",
            accelerated=True,
            expected_generation=store.generation,
        )
    )
    target = store.config.mapping.playbacks["mc_encoder_1"]
    assert (target.page, target.executor, target.kind, target.accelerated) == ("current", 3, "fader", True)


async def test_changing_the_action_leaves_no_old_fields(setup):
    _, store, tools = setup
    await store.apply(EXEC_1)
    await _enable(store)
    await tools["mapping_assign"].handler(
        _args(control="mc_click_1", action="hardkey", hardkey="PAUSE", expected_generation=store.generation)
    )
    assert "mc_click_1" not in store.config.mapping.playbacks
    assert store.config.mapping.keys["mc_click_1"].hardkey == "PAUSE"


async def test_assign_encoder_replaces_the_list_and_keeps_the_others(setup):
    _, store, tools = setup
    await _enable(store)
    before = {entry.id: entry for entry in store.config.mapping.encoders}
    await tools["mapping_assign"].handler(
        {
            "device": "asl-mk2-e4b3",
            "control": "encoder.2",
            "scope": "global",
            "action": "encoder",
            "attribute": "Pan",
            "expected_generation": store.generation,
        }
    )
    after = {entry.id: entry for entry in store.config.mapping.encoders}
    assert set(after) == set(before)
    assert after[2].attribute == "Pan"
    assert all(after[ident] == before[ident] for ident in before if ident != 2)


async def test_assign_modifier(setup):
    _, store, tools = setup
    await _enable(store)
    await tools["mapping_assign"].handler(
        _args(action="modifier", hardkey="MA", expected_generation=store.generation)
    )
    assert store.config.mapping.modifiers["mc_click_2"].hardkey == "MA"


async def test_assign_global_can_replace_the_hiding_bank_entry(setup):
    _, store, tools = setup
    await store.apply(
        {"mapping": {"device_banks": {ENC: {"bank_size": 5, "2": {"keys": {"mc_click_2": {"hardkey": "BLIND"}}}}}}}
    )
    await _enable(store)
    result = await tools["mapping_assign"].handler(
        _args(action="hardkey", hardkey="PAUSE", replace_override_in=2, expected_generation=store.generation)
    )
    assert 2 not in store.config.mapping.device_banks[ENC].banks
    assert result["hidden_by_banks"] == []
    shown = await tools["mapping_get"].handler({"device": ENC, "bank": 2, "control": "mc_click_2"})
    assert shown["controls"][0]["assignment"] == {"action": "hardkey", "hardkey": "PAUSE"}


async def test_command_needs_allow_commands(setup):
    _, store, tools = setup
    await _enable(store)
    arguments = _args(action="command", command="Go Exec 1.1")
    await _raises(
        tools["mapping_assign"], {**arguments, "expected_generation": store.generation}, "mcp.allow_commands"
    )
    assert "mc_click_2" not in store.config.mapping.keys
    await store.apply({"mcp": {"allow_commands": True}})
    await tools["mapping_assign"].handler({**arguments, "expected_generation": store.generation})
    assert store.config.mapping.keys["mc_click_2"].command == "Go Exec 1.1"


async def test_unchanged_command_may_be_kept_without_the_switch(setup):
    _, store, tools = setup
    await store.apply({"mapping": {"keys": {"mc_click_2": {"command": "Go Exec 1.1"}}}})
    await _enable(store)
    await tools["mapping_assign"].handler(
        _args(action="command", command="Go Exec 1.1", expected_generation=store.generation)
    )


async def test_assign_writes_a_journal_line_with_device_control_scope_and_command(setup, caplog):
    _, store, tools = setup
    await _enable(store, allow_commands=True)
    with caplog.at_level(logging.INFO, logger="ma2pi.mcp"):
        await tools["mapping_assign"].handler(
            _args(scope="bank", bank=2, action="command", command="Go Exec 1.1", expected_generation=store.generation)
        )
    [line] = [record.getMessage() for record in caplog.records if record.name == "ma2pi.mcp"]
    assert "mapping_assign" in line and ENC in line and "mc_click_2" in line and "Bank 2" in line
    assert "Go Exec 1.1" in line


# ---------------------------------------------------------------------------
# mapping_clear


async def test_clear_bank_entry_shows_the_inherited_assignment_again(setup):
    _, store, tools = setup
    await store.apply(
        {
            "mapping": {
                **EXEC_1["mapping"],
                "device_banks": {ENC: {"bank_size": 5, "3": {"playbacks": {"mc_click_1": {"executor": 20}}}}},
            }
        }
    )
    await _enable(store)
    result = await tools["mapping_clear"].handler(
        {"device": ENC, "control": "mc_click_1", "scope": "bank", "bank": 3, "expected_generation": store.generation}
    )
    assert result["saved"] is True
    shown = await tools["mapping_get"].handler({"device": ENC, "bank": 3, "control": "mc_click_1"})
    row = shown["controls"][0]
    assert row["assignment"]["executor"] == 11 and row["source"] == "inherited-offset"


async def test_clear_global_entry(setup):
    _, store, tools = setup
    await store.apply(EXEC_1)
    await _enable(store)
    await tools["mapping_clear"].handler(
        {"device": ENC, "control": "mc_click_1", "scope": "global", "expected_generation": store.generation}
    )
    assert "mc_click_1" not in store.config.mapping.playbacks


async def test_clear_without_an_entry_writes_nothing(setup):
    _, store, tools = setup
    await _enable(store)
    generation = store.generation
    result = await tools["mapping_clear"].handler(
        {"device": ENC, "control": "mc_row1_1", "scope": "global", "expected_generation": generation}
    )
    assert result["saved"] is False and "nichts entfernt" in result["note"]
    assert store.generation == generation


async def test_clear_is_refused_while_write_is_off_and_when_stale(setup):
    _, store, tools = setup
    arguments = {"device": ENC, "control": "mc_click_1", "scope": "global"}
    await _raises(tools["mapping_clear"], {**arguments, "expected_generation": 0}, "mcp.write")
    await _enable(store)
    await _raises(tools["mapping_clear"], {**arguments, "expected_generation": 0}, "Veraltet")


async def test_assign_over_http_end_to_end(setup):
    from .mcp_helpers import rpc

    client, store, _ = setup
    await _enable(store)
    headers = {"Content-Type": "application/json", "MCP-Protocol-Version": "2025-06-18"}
    arguments = _args(action="hardkey", hardkey="PAUSE", expected_generation=store.generation)
    call = rpc("tools/call", {"name": "mapping_assign", "arguments": arguments})
    result = (await (await client.post("/mcp", data=call, headers=headers)).json())["result"]
    assert result["isError"] is False
    assert result["structuredContent"]["saved"] is True
    assert store.config.mapping.keys["mc_click_2"].hardkey == "PAUSE"
    stale = rpc("tools/call", {"name": "mapping_assign", "arguments": arguments}, ident=2)
    refused = (await (await client.post("/mcp", data=stale, headers=headers)).json())["result"]
    assert refused["isError"] is True and "Veraltet" in refused["content"][0]["text"]
