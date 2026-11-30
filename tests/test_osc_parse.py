"""OSC 1.0 parser and address matching."""

from __future__ import annotations

import pytest

from ma2pi.osc.match import first_match, match_pattern, substitute
from ma2pi.osc.parse import (
    OscParseError,
    encode_bundle,
    encode_message,
    parse_packet,
)


def test_parse_simple_message():
    raw = encode_message("/cue/21.5/start")
    messages = parse_packet(raw)
    assert len(messages) == 1
    assert messages[0].address == "/cue/21.5/start"
    assert messages[0].args == ()


def test_parse_message_with_args():
    raw = encode_message("/cmd", "Go Executor 1.5", 2)
    msg = parse_packet(raw)[0]
    assert msg.address == "/cmd"
    assert msg.args == ("Go Executor 1.5", 2)


def test_parse_bundle_in_order():
    a = encode_message("/a")
    b = encode_message("/b", 1)
    messages = parse_packet(encode_bundle(a, b))
    assert [m.address for m in messages] == ["/a", "/b"]
    assert messages[1].args == (1,)


def test_parse_rejects_garbage():
    with pytest.raises(OscParseError):
        parse_packet(b"\xff\x00not-osc")


def test_match_named_and_star():
    assert match_pattern("/cue/{cue}/start", "/cue/21.5/start") == {"cue": "21.5"}
    assert match_pattern("/workspace/*/cue/{cue}/start", "/workspace/hamlet/cue/3/start") == {
        "cue": "3"
    }
    assert match_pattern("/cue/{cue}/start", "/cue/21.5/stop") is None


def test_first_match_wins():
    patterns = ["/cue/{cue}/start", "/cue/{cue}/start"]
    hit = first_match(patterns, "/cue/1/start")
    assert hit == (0, {"cue": "1"})


def test_substitute_path_and_args():
    text = substitute("Go Exec {page}.{exec} Cue {cue}", {"cue": "21.5", "page": "1", "exec": "5"})
    assert text == "Go Exec 1.5 Cue 21.5"
    assert substitute("$1", {}, ("Hello",)) == "Hello"
