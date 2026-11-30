"""Sessions of browsers and MCP writers on a wiring graph.

A session is a daemon-assigned label, a colour and the graph it has open.
Browsers are ``User 1``, ``User 2``; an MCP write is ``MCP1``. A name sent by
the client is discarded. The session lives in memory and drops when it stops
checking in. The snapshot published on the event bus never carries a token,
a PIN or a password.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..config.limits import GRAPH_ID_MAX_LENGTH

#: Distinct colours. A living session keeps its colour; two living sessions
#: never share one until every colour is already taken.
PALETTE = (
    "#e4572e",
    "#17bebb",
    "#f3a712",
    "#2e86ab",
    "#a23b72",
    "#3d8b6e",
    "#6c5ce7",
    "#c44900",
)

#: A session that has not checked in for this long is gone.
TTL = 15.0
#: At most one presence snapshot on the bus per second.
PUBLISH_INTERVAL = 1.0
#: Reserved for the daemon's own MCP writer.
MCP_ID = "mcp"
_ID_MAX = 64


class PresenceError(ValueError):
    """The heartbeat could not be stored."""


@dataclass(frozen=True)
class Touch:
    kind: str
    id: str

    def as_dict(self) -> dict[str, str]:
        return {"kind": self.kind, "id": self.id}


@dataclass
class Session:
    id: str
    graph: str
    color: str
    touch: Touch | None
    written: tuple[Touch, ...]
    seen: float
    slot: int
    mcp: bool

    @property
    def name(self) -> str:
        if self.mcp:
            return f"MCP{self.slot}"
        return f"User {self.slot}"


def _public(session: Session) -> dict[str, Any]:
    return {
        "id": session.id,
        "name": session.name,
        "color": session.color,
        "graph": session.graph,
        "touch": None if session.touch is None else session.touch.as_dict(),
        "written": [item.as_dict() for item in session.written],
    }


class WiringPresence:
    """In-memory sessions, coloured from ``PALETTE`` and dropped after ``TTL``."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._sessions: dict[str, Session] = {}
        self._last_publish = -PUBLISH_INTERVAL
        self._dirty = False

    def beat(
        self,
        *,
        session_id: str,
        name: str,
        graph: str,
        touch: Touch | None,
        written: tuple[Touch, ...] | None = None,
    ) -> dict[str, Any] | None:
        """Refresh one session. An empty ``graph`` removes it. Returns its public view.

        ``name`` is discarded. The label is ``User N`` or ``MCPN``, the lowest
        free number of that kind, kept for as long as the session lives.
        """

        del name
        self._check_id(session_id)
        now = self._clock()
        self._drop_expired(now)
        if graph == "":
            if self._sessions.pop(session_id, None) is not None:
                self._dirty = True
            return None
        self._check_graph(graph)
        current = self._sessions.get(session_id)
        mcp = current.mcp if current is not None else session_id.startswith("mcp")
        slot = current.slot if current is not None else self._claim_slot(mcp)
        pieces = written if written is not None else ((touch,) if touch is not None else ())
        self._sessions[session_id] = Session(
            id=session_id,
            graph=graph,
            color=current.color if current is not None else self._next_color(),
            touch=touch,
            written=pieces,
            seen=now,
            slot=slot,
            mcp=mcp,
        )
        self._dirty = True
        return _public(self._sessions[session_id])

    def announce_mcp(
        self,
        tool: str,
        graph: str,
        touch: Touch | None,
        written: tuple[Touch, ...] = (),
    ) -> dict[str, Any]:
        """One short session for a write that just landed. ``tool`` is not the label."""

        del tool
        recorded = self.beat(
            session_id=MCP_ID,
            name="",
            graph=graph,
            touch=touch,
            written=written,
        )
        if recorded is None:
            raise PresenceError("graph: Kennung des Graphen erwartet")
        return recorded

    def snapshot(self) -> list[dict[str, Any]]:
        """Living sessions. Expired ones are dropped."""

        self._drop_expired(self._clock())
        return [_public(session) for session in self._sessions.values()]

    def publish(self, bus: Any) -> bool:
        """Send one snapshot when a second has passed since the last one."""

        now = self._clock()
        if self._drop_expired(now):
            self._dirty = True
        if not self._dirty or now - self._last_publish < PUBLISH_INTERVAL:
            return False
        bus.publish({"type": "presence", "data": {"sessions": self.snapshot()}})
        self._last_publish = now
        self._dirty = False
        return True

    def _drop_expired(self, now: float) -> bool:
        stale = [key for key, session in self._sessions.items() if now - session.seen >= TTL]
        for key in stale:
            del self._sessions[key]
        return bool(stale)

    def _claim_slot(self, mcp: bool) -> int:
        used = {session.slot for session in self._sessions.values() if session.mcp is mcp}
        slot = 1
        while slot in used:
            slot += 1
        return slot

    def _next_color(self) -> str:
        used = {session.color for session in self._sessions.values()}
        for color in PALETTE:
            if color not in used:
                return color
        return PALETTE[len(self._sessions) % len(PALETTE)]

    @staticmethod
    def _check_id(session_id: str) -> None:
        if (
            not isinstance(session_id, str)
            or not session_id
            or len(session_id) > _ID_MAX
            or any(not (char.isalnum() or char in "_-") for char in session_id)
        ):
            raise PresenceError("id: Kennung der Sitzung erwartet")

    @staticmethod
    def _check_graph(graph: str) -> None:
        if not isinstance(graph, str) or not graph or len(graph) > GRAPH_ID_MAX_LENGTH:
            raise PresenceError("graph: Kennung des Graphen erwartet")
