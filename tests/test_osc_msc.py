"""grandMA2 Ethernet MSC gold packets from the manual."""

from __future__ import annotations

import pytest

from ma2pi.osc.msc import (
    build_packet,
    fire_packet,
    format_cue,
    go_off_packet,
    go_packet,
    packet_for,
    parse_ethernet,
    set_packet,
)

# Manual SysEx for Go cue 35 / Fire macro 1; length is total packet size
# (12-byte header + SysEx). The MA help text writes 0x18/0x13 but means
# decimal 25/20 — those are 0x19/0x14.
GO_CUE_35 = bytes.fromhex(
    "47 4D 41 00 4D 53 43 00 19 00 00 00 F0 7F 7F 02 7F 01 33 35 2E 30 30 30 F7".replace(
        " ", ""
    )
)
FIRE_MACRO_1 = bytes.fromhex(
    "47 4D 41 00 4D 53 43 00 14 00 00 00 F0 7F 7F 02 7F 07 01 F7".replace(" ", "")
)


def test_go_cue_35_matches_manual():
    assert go_packet(35) == GO_CUE_35


def test_fire_macro_1_matches_manual():
    assert fire_packet(1) == FIRE_MACRO_1


def test_go_cue_37_2_exec_5_page_1_sysex_data():
    packet = go_packet("37.2", exec=5, page=1)
    # After command byte 01: 33 37 2E 32 30 30 00 35 2E 31 then F7
    assert packet[12:18] == bytes.fromhex("F07F7F027F01")
    assert packet[18:-1] == bytes.fromhex("33372E32303000352E31")
    assert packet[-1] == 0xF7


def test_cue_three_decimals():
    assert format_cue("21.5") == "21.500"
    assert format_cue(21.5) == "21.500"


def test_packet_for_go_route_fields():
    assert packet_for("go", cue="35") == GO_CUE_35


def test_packet_for_writes_device_or_group_id():
    device = packet_for("go", cue="35", send="device", device=5)
    assert device[14] == 0x05
    assert device[16] == 0x7F
    assert packet_for("go", cue="35", send="group", group=1)[14] == 0x70
    assert packet_for("go", cue="35", send="group", group=15)[14] == 0x7E


def test_parse_go_and_off_gold_bytes():
    go = parse_ethernet(GO_CUE_35)
    assert go is not None
    assert go.command == "go"
    assert go.cue == "35.000"
    assert go.device == 0x7F
    assert go.exec is None
    assert go.page is None
    off = parse_ethernet(go_off_packet(cue="12", exec=5, page=1))
    assert off is not None
    assert off.command == "go_off"
    assert off.cue == "12.000"
    assert off.exec == "5"
    assert off.page == "1"


def test_parse_set_reads_fader_executor_page_and_unit():
    manual = build_packet("set", data=bytes((0x02, 0x02, 0x4C, 0x39)))
    event = parse_ethernet(manual)
    assert event is not None
    assert (event.command, event.exec, event.page) == ("set", "3", "2")
    assert event.value == pytest.approx(0.45, abs=0.001)
    full = parse_ethernet(build_packet("set", data=bytes((0x0E, 0x01, 0x7F, 0x7F))))
    assert full is not None
    assert (full.exec, full.page) == ("15", "1")
    assert full.value == 1.0
    half = parse_ethernet(set_packet(fader=1, page=1, value=50))
    assert half is not None and half.value == pytest.approx(0.5, abs=0.001)


def test_parse_drops_fire_and_garbage():
    assert parse_ethernet(b"not msc") is None
    assert parse_ethernet(fire_packet(1)) is None
