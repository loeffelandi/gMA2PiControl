"""Start and shutdown order of ``run_daemon`` (change ``modularize-backend-packages``).

The order matters on the Pi: the releases of held controls must leave before
the connection closes, the MIDI remotes and the shutdown service close before
the client, and the input devices close last.  The test records the calls and
pins the order so the daemon can be restructured safely.
"""

from __future__ import annotations

import asyncio

from ma2pi import daemon as daemon_mod
from ma2pi.hid_input import HidManager
from ma2pi.ma2_client import Ma2Client
from ma2pi.mapping import MappingEngine
from ma2pi.midi_input import MidiManager
from ma2pi.midi_remote_service import MidiRemoteService
from ma2pi.playback import PlaybackRouter
from ma2pi.power import PowerService
from ma2pi.web_service import WebService


def _record(monkeypatch, events: list[str], target, name: str, label: str) -> None:
    original = getattr(target, name)

    if asyncio.iscoroutinefunction(original):

        async def wrapper(self, *args, **kwargs):
            events.append(label)
            return await original(self, *args, **kwargs)

    else:

        def wrapper(self, *args, **kwargs):
            events.append(label)
            return original(self, *args, **kwargs)

    monkeypatch.setattr(target, name, wrapper)


class _FakeBus:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    def close_all(self) -> None:
        self._events.append("web.bus.close_all")

    def publish(self, payload) -> None:
        pass


class _Closable:
    def __init__(self, events: list[str], label: str) -> None:
        self._events = events
        self._label = label

    async def close(self) -> None:
        self._events.append(self._label)

    async def cleanup(self) -> None:
        self._events.append(self._label)


def _fake_web(events: list[str]) -> WebService:
    async def idle() -> None:
        try:
            await asyncio.sleep(3600)
        except asyncio.CancelledError:
            events.append("web.task.cancelled")
            raise

    async def recovery_idle() -> None:
        try:
            await asyncio.sleep(3600)
        except asyncio.CancelledError:
            events.append("web.recovery_task.cancelled")
            raise

    return WebService(
        runner=_Closable(events, "web.runner.cleanup"),
        broadcast_task=asyncio.create_task(idle(), name="ma2pi-fake-web"),
        bus=_FakeBus(events),
        network=_Closable(events, "web.network.close"),
        recovery_task=asyncio.create_task(recovery_idle(), name="ma2pi-fake-recovery"),
    )


async def test_run_daemon_start_and_shutdown_order(monkeypatch, make_config) -> None:
    events: list[str] = []
    cfg = make_config(lambda d: d["led"].update({"enabled": False}))

    async def fake_start_web(*args, **kwargs):
        events.append("web.start")
        return _fake_web(events)

    monkeypatch.setattr(daemon_mod, "start_web", fake_start_web)
    monkeypatch.setattr("ma2pi.hid_input.EvdevSource.list_devices", lambda self: [])
    monkeypatch.setattr("ma2pi.midi_input.list_midi_devices", lambda: [])
    _record(monkeypatch, events, Ma2Client, "start", "client.start")
    _record(monkeypatch, events, Ma2Client, "shutdown", "client.shutdown")
    _record(monkeypatch, events, MidiRemoteService, "start", "midi_remote.start")
    _record(monkeypatch, events, MidiRemoteService, "close", "midi_remote.close")
    _record(monkeypatch, events, PowerService, "close", "power.close")
    _record(monkeypatch, events, HidManager, "close", "hid.close")
    _record(monkeypatch, events, MidiManager, "close", "midi.close")
    _record(monkeypatch, events, PlaybackRouter, "cleanup", "playback.cleanup")
    _record(monkeypatch, events, MappingEngine, "cleanup", "engine.cleanup")
    _record(monkeypatch, events, MappingEngine, "stop", "engine.stop")
    from ma2pi.osc.receiver import OscReceiver

    _record(monkeypatch, events, OscReceiver, "close", "osc.close")

    real_sleep = asyncio.sleep

    async def sleep(delay, *args, **kwargs):
        if delay == 0.05:
            events.append("sleep(0.05)")
        return await real_sleep(delay, *args, **kwargs)

    monkeypatch.setattr(daemon_mod.asyncio, "sleep", sleep)

    stop_holder: list[asyncio.Event] = []

    class CapturingEvent(asyncio.Event):
        def __init__(self) -> None:
            super().__init__()
            stop_holder.append(self)

    monkeypatch.setattr(daemon_mod.asyncio, "Event", CapturingEvent)
    daemon_task = asyncio.create_task(daemon_mod.run_daemon(cfg, dry_run=True))
    await real_sleep(0.1)
    for ev in stop_holder:
        ev.set()
    assert await asyncio.wait_for(daemon_task, timeout=5.0) == 0

    assert events[:3] == ["client.start", "midi_remote.start", "web.start"]
    shutdown = events[3:]
    # ``hid.close`` and ``midi.close`` run twice on purpose: once in the
    # ``finally`` of the input tasks when they are cancelled, once at the end.
    assert shutdown == [
        "engine.stop",
        "hid.close",
        "midi.close",
        "osc.close",
        "playback.cleanup",
        "engine.cleanup",
        "sleep(0.05)",
        "midi_remote.close",
        "power.close",
        "client.shutdown",
        "web.recovery_task.cancelled",
        "web.network.close",
        "web.task.cancelled",
        "web.bus.close_all",
        "web.runner.cleanup",
        "hid.close",
        "midi.close",
    ]
