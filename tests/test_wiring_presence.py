"""Wiring presence: colours, expiry, the heartbeat route and a coalesced event."""

from __future__ import annotations

import dataclasses
import json

from aiohttp.test_utils import TestClient, TestServer

from ma2pi.web import create_app
from ma2pi.web.keys import BUS_KEY, PRESENCE_KEY
from ma2pi.web.presence import TTL, Touch, WiringPresence

TOKEN = "super-secret-token-value"


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_two_sessions_get_different_colours_and_keep_them() -> None:
    presence = WiringPresence(clock=Clock())
    first = presence.beat(session_id="tab-a", name="Ada", graph="show", touch=None)
    second = presence.beat(session_id="tab-b", name="Bea", graph="show", touch=Touch("node", "go"))
    assert first is not None and second is not None
    assert first["name"] == "User 1"
    assert second["name"] == "User 2"
    assert first["color"] != second["color"]
    again = presence.beat(session_id="tab-a", name="Ada", graph="show", touch=None)
    assert again is not None and again["color"] == first["color"]
    assert again["name"] == "User 1"
    assert second["touch"] == {"kind": "node", "id": "go"}


def test_a_silent_session_drops_and_its_colour_can_be_reused() -> None:
    clock = Clock()
    presence = WiringPresence(clock=clock)
    first = presence.beat(session_id="tab-a", name="Ada", graph="show", touch=None)
    presence.beat(session_id="tab-b", name="Bea", graph="show", touch=None)
    clock.now = TTL
    assert presence.snapshot() == []
    reused = presence.beat(session_id="tab-c", name="Cleo", graph="show", touch=None)
    assert reused is not None and first is not None
    assert reused["color"] == first["color"]


def test_a_freed_number_goes_to_the_next_browser_and_the_other_keeps_its_name() -> None:
    presence = WiringPresence(clock=Clock())
    presence.beat(session_id="tab-a", name="Ada", graph="show", touch=None)
    presence.beat(session_id="tab-b", name="Bea", graph="show", touch=None)
    presence.beat(session_id="tab-a", name="Ada", graph="", touch=None)
    fresh = presence.beat(session_id="tab-c", name="Cleo", graph="show", touch=None)
    assert fresh is not None and fresh["name"] == "User 1"
    staying = next(session for session in presence.snapshot() if session["id"] == "tab-b")
    assert staying["name"] == "User 2"


def test_leaving_drops_the_session() -> None:
    presence = WiringPresence(clock=Clock())
    presence.beat(session_id="tab-a", name="Ada", graph="show", touch=None)
    presence.beat(session_id="tab-a", name="Ada", graph="", touch=None)
    assert presence.snapshot() == []
    assert TOKEN not in json.dumps(presence.snapshot())


def test_publish_coalesces_to_one_event_per_second() -> None:
    clock = Clock()
    presence = WiringPresence(clock=clock)
    sent: list[dict] = []

    class Bus:
        def publish(self, event: dict) -> None:
            sent.append(event)

    presence.beat(session_id="tab-a", name="Ada", graph="show", touch=None)
    assert presence.publish(Bus()) is True
    presence.beat(session_id="tab-b", name="Bea", graph="show", touch=None)
    assert presence.publish(Bus()) is False
    clock.now = 1.0
    assert presence.publish(Bus()) is True
    assert [event["type"] for event in sent] == ["presence", "presence"]
    assert [session["id"] for session in sent[1]["data"]["sessions"]] == ["tab-a", "tab-b"]
    assert TOKEN not in json.dumps(sent)


def test_mcp_session_is_numbered_without_the_tool_name() -> None:
    presence = WiringPresence(clock=Clock())
    recorded = presence.announce_mcp(
        "wiring_save_graph", "show", Touch("node", "go"), (Touch("node", "key"), Touch("node", "go"))
    )
    assert recorded["name"] == "MCP1"
    assert "wiring_save_graph" not in recorded["name"]
    assert recorded["touch"] == {"kind": "node", "id": "go"}
    assert recorded["written"] == [
        {"kind": "node", "id": "key"},
        {"kind": "node", "id": "go"},
    ]
    assert set(recorded) == {"id", "name", "color", "graph", "touch", "written"}


def _app(config, tmp_path):
    config = dataclasses.replace(config, mcp=dataclasses.replace(config.mcp, token=TOKEN))
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html></html>")
    app = create_app(config, dist_dir=dist)
    app[PRESENCE_KEY] = WiringPresence(clock=Clock())
    return app


async def test_heartbeat_is_a_write_and_fans_out(config, tmp_path) -> None:
    http = TestClient(TestServer(_app(config, tmp_path)))
    await http.start_server()
    try:
        refused = await http.post("/api/wiring/presence", json={"id": "tab-a", "graph": "show"})
        assert refused.status == 403
        queue = http.app[BUS_KEY].subscribe()
        response = await http.post(
            "/api/wiring/presence",
            json={"id": "tab-a", "name": "Ada", "graph": "show", "touch": {"kind": "node", "id": "go"}},
            headers={"X-Ma2pi-Request": "1"},
        )
        assert response.status == 200
        body = await response.json()
        event = queue.get_nowait()
        assert TOKEN not in json.dumps({"body": body, "event": event})
        assert event["type"] == "presence"
        assert event["data"]["sessions"][0]["id"] == "tab-a"
        assert event["data"]["sessions"][0]["name"] == "User 1"
        assert body["session"]["name"] == "User 1"
    finally:
        await http.close()


async def test_a_reserved_id_is_rejected(config, tmp_path) -> None:
    http = TestClient(TestServer(_app(config, tmp_path)))
    await http.start_server()
    try:
        response = await http.post(
            "/api/wiring/presence",
            json={"id": "mcp", "graph": "show"},
            headers={"X-Ma2pi-Request": "1"},
        )
        assert response.status == 422
    finally:
        await http.close()
