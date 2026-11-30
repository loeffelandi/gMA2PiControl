"""Input pipeline: the queue consumer and the learn loops."""

from __future__ import annotations

import asyncio

from .activity import ActivityTracker, describe_input
from .device_learn import DeviceLearnManager
from .events import DeviceLost, InputEvent
from .learn import LearnManager
from .mapping import MappingEngine
from .playback import PlaybackRouter
from .power import PowerService


async def process_input(
    queue: "asyncio.Queue[InputEvent | DeviceLost]",
    engine: MappingEngine,
    learn: LearnManager,
    bus,
    playback: PlaybackRouter | None = None,
    device_learn: DeviceLearnManager | None = None,
    activity: ActivityTracker | None = None,
    power: PowerService | None = None,
    graph=None,
    banks=None,
) -> None:
    def rest(event: InputEvent) -> None:
        if playback is None or not playback.handle(event):
            engine.handle(event)

    def dispatch(event: InputEvent) -> None:
        # The span from retag to handle is one input. A bank change inside it
        # means the current value event switched the bank and is an anchor.
        if playback is not None and hasattr(playback, "begin_input"):
            playback.begin_input()
        try:
            # Software banks: every layer below sees the active bank, not the
            # bank of the channel the device sent on.
            if banks is not None:
                event = banks.retag(event)
            # The graph reads every event first; a control it took (``consume``)
            # does not reach playback router and mapping.
            if graph is not None and graph.on_event(event):
                return
            rest(event)
        finally:
            if playback is not None and hasattr(playback, "end_input"):
                playback.end_input()

    if graph is not None and hasattr(graph.sinks, "rest"):
        graph.sinks.rest = rest

    while True:
        item = await queue.get()
        if activity is not None:
            if isinstance(item, DeviceLost):
                activity.record_rx(
                    "system", "device-lost", f"{item.device}: {item.reason}"
                )
            else:
                activity.record_rx(
                    item.device or "system", item.kind, describe_input(item)
                )
        if isinstance(item, DeviceLost):
            if power is not None:
                power.reset_combo()
            if learn.active:
                publish_learn(bus, learn.cancel())
            if device_learn is not None:
                event = device_learn.device_lost(item.device)
                if bus is not None and isinstance(event, dict):
                    bus.publish({"type": "device_learn", "data": event})
            if playback is not None and hasattr(playback, "release_device"):
                playback.release_device(item.device)
            engine.release_device(item.device)
            if graph is not None:
                graph.device_lost(item.device)
            if banks is not None:
                banks.device_reopened(item.device)
        elif learn.active:
            # Learn owns all input while a session is open; no mapping action
            # may reach the onPC, including the captured key's release.
            if power is not None:
                power.reset_combo()
            if graph is not None:
                graph.suspend()
            publish_learn(bus, learn.feed(item))
        elif not item.control and item.note is not None:
            # Unbound MIDI notes only exist for learn passthrough; never map them.
            continue
        elif (
            device_learn is not None
            and device_learn.session is not None
            and device_learn.session.device == item.device
        ):
            # A device learn session consumes the selected device completely,
            # including events that were queued before it started.
            if power is not None:
                power.reset_combo()
            if graph is not None:
                graph.suspend()
            continue
        else:
            if power is not None:
                # The shutdown chord withholds its last key and swallows the
                # confirm presses, so none of them reaches the onPC.
                outcome = power.filter(item)
                for replayed in outcome.forward:
                    dispatch(replayed)
                if outcome.swallow:
                    continue
            dispatch(item)


def publish_learn(bus, result) -> None:
    if bus is None or result is None:
        return
    from .web import learn_event

    bus.publish(learn_event(result))


async def learn_loop(learn: LearnManager, bus) -> None:
    """Finish encoder windows and idle sessions even without new input."""

    while True:
        await asyncio.sleep(0.1)
        if learn.active:
            publish_learn(bus, learn.poll())


async def device_learn_loop(device_learn: DeviceLearnManager, bus=None) -> None:
    """Timeout active device learn sessions and publish state transitions."""

    while True:
        await asyncio.sleep(0.2)
        event = device_learn.poll()
        if bus is not None and isinstance(event, dict):
            bus.publish({"type": "device_learn", "data": event})
