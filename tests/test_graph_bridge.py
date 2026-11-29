"""The graph on the real paths: pipeline, engine owner keys, playback, LEDs, apply swap."""

from __future__ import annotations

import asyncio
import contextlib

from ma2pi.events import DeviceLost, InputEvent
from ma2pi.graph.runtime import GraphRuntime
from ma2pi.graph_bridge import GraphBridge
from ma2pi.mapping import MappingEngine
from ma2pi.pipeline import process_input
from ma2pi.playback import PlaybackRouter

from .graph_helpers import graph_config, key, make_graph
from .test_graph_nodes import ASL, ctrl


class Sink:
    """What reaches the console: keys, commands, encoder slots."""

    def __init__(self) -> None:
        self.actions: list[tuple] = []

    def press(self, keyname: str, hold: bool = False) -> None:
        self.actions.append(("press", keyname))

    def release(self, keyname: str) -> None:
        self.actions.append(("release", keyname))

    def command(self, text: str) -> None:
        self.actions.append(("command", text))

    def screen_shortcut(self, screen: int) -> None:
        self.actions.append(("screen_shortcut", screen))

    def encoder_slot(self, slot: int, delta: float, screen: bool = False) -> None:
        self.actions.append(("screen_slot" if screen else "slot", slot, delta))

    def encoder_attribute(self, name: str, value: float) -> None:
        self.actions.append(("attribute", name, value))

    def encoder_press(self, slot: int, pressed: bool, screen: bool = False) -> None:
        self.actions.append(("press_enc", slot, pressed, screen))

    def encoder_resolution(self, slot: int, screen: bool = False) -> None:
        self.actions.append(("resolution", slot, screen))

    def toggle_screen_mode(self) -> None:
        self.actions.append(("screen_mode",))

    def playback_button(self, page, executor, button, pressed) -> None:
        self.actions.append(("pb_button", page, executor, button, pressed))

    def playback_fader(self, page, executor, value) -> None:
        self.actions.append(("pb_fader", page, executor, value))

    def take(self) -> list[tuple]:
        actions, self.actions = self.actions, []
        return actions


class Feedback:
    def __init__(self) -> None:
        self.leds: list[tuple] = []
        self.forgotten = 0
        #: ``(owner, device, held)`` of every ``hold_bank_indicator`` call, and released prefixes.
        self.holds: list[tuple] = []
        self.released: list[str] = []

    def set_graph_led(self, device, note, color, level) -> None:
        self.leds.append((device, note, color, level))

    def forget_graph_leds(self) -> None:
        self.forgotten += 1

    def hold_bank_indicator(self, owner, device, held) -> None:
        self.holds.append((owner, device, held))

    def release_bank_indicators(self, prefix) -> None:
        self.released.append(prefix)


class Led:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def set_button(self, note, color, level) -> None:
        self.calls.append((note, color, level))


class Setup:
    def __init__(self, make_config, nodes, wires) -> None:
        self.config = graph_config(make_config, {"g": make_graph(nodes, wires)})
        self.sink = Sink()
        self.engine = MappingEngine(self.config, self.sink)
        self.playback = PlaybackRouter(self.engine, self.sink)
        self.feedback = Feedback()
        self.holder: dict = {}
        self.bridge = GraphBridge(self.engine, self.playback, self.feedback, self.holder)
        self.graph = GraphRuntime(self.bridge)
        self.graph.load_config(self.config)
        self.queue: asyncio.Queue = asyncio.Queue()

    async def feed(self, *items) -> None:
        for item in items:
            await self.queue.put(item)
        task = asyncio.create_task(
            process_input(
                self.queue, self.engine, _Idle(), None, self.playback, graph=self.graph
            )
        )
        try:
            while not self.queue.empty():
                await asyncio.sleep(0)
            await asyncio.sleep(0.01)
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


class _Idle:
    active = False


async def test_graph_key_reaches_the_console_through_the_engine(make_config):
    s = Setup(
        make_config,
        {"k": ctrl("fix", consume=True), "o": {"type": "ma.hardkey", "hardkey": "SET"}},
        {"o.in": "k.held"},
    )
    await s.feed(key("fix", 1), key("fix", 0))
    assert s.sink.take() == [("press", "SET"), ("release", "SET")]


async def test_consumed_control_does_not_reach_the_mapping(make_config):
    plain = Setup(make_config, {"n": {"type": "meta.note", "text": "x"}}, {})
    await plain.feed(key("fix", 1), key("fix", 0))
    assert plain.sink.take() != []  # without the graph the mapping answers
    taken = Setup(make_config, {"k": ctrl("fix", consume=True)}, {})
    await taken.feed(key("fix", 1), key("fix", 0))
    assert taken.sink.take() == []


async def test_graph_and_mapping_share_one_console_key(make_config):
    s = Setup(
        make_config,
        {"k": ctrl("fix"), "o": {"type": "ma.hardkey", "hardkey": "FIX"}},
        {"o.in": "k.held"},
    )
    await s.feed(key("fix", 1))
    pressed = [a for a in s.sink.take() if a[0] == "press"]
    assert pressed.count(("press", "FIX")) == 1
    await s.feed(key("fix", 0))
    assert [a for a in s.sink.take() if a[0] == "release"].count(("release", "FIX")) == 1


async def test_device_lost_releases_held_graph_keys(make_config):
    s = Setup(
        make_config,
        {"k": ctrl("fix", consume=True), "o": {"type": "ma.hardkey", "hardkey": "SET"}},
        {"o.in": "k.held"},
    )
    await s.feed(key("fix", 1), DeviceLost("cherry-g86", "unplugged"))
    assert s.sink.take() == [("press", "SET"), ("release", "SET")]


async def test_apply_releases_and_reloads(make_config):
    s = Setup(
        make_config,
        {"k": ctrl("fix", consume=True), "o": {"type": "ma.hardkey", "hardkey": "SET"}},
        {"o.in": "k.held"},
    )
    await s.feed(key("fix", 1))
    s.sink.take()
    s.graph.release_all(send=True)
    assert s.sink.take() == [("release", "SET")]
    s.graph.load_config(s.config)
    assert s.sink.take() == []  # a key still held across the swap is not pressed again


def test_led_goes_to_the_led_output_of_its_device_else_to_the_feedback(make_config):
    s = Setup(make_config, {"c": {"type": "input.constant"}}, {})
    led = Led()
    s.holder.update({"led": led, "device": ASL})
    s.bridge.led("graph:g.l", ASL, 3, 5, 100)
    s.bridge.led("graph:g.l", "other", 4, 6, 50)
    assert led.calls == [(3, 5, 100)]
    assert s.feedback.leds == [("other", 4, 6, 50)]


def test_led_states_are_shown_again_when_the_led_output_opens(make_config):
    s = Setup(make_config, {"c": {"type": "input.constant"}}, {})
    s.bridge.led("graph:g.l", ASL, 3, 5, 100)
    assert s.feedback.leds == [(ASL, 3, 5, 100)]
    led = Led()
    s.holder.update({"led": led, "device": ASL})
    s.bridge.resend_leds(ASL)
    assert led.calls == [(3, 5, 100)]


async def test_graph_encoder_turn_is_accumulated_by_the_engine(make_config):
    s = Setup(
        make_config,
        {"e": ctrl("encoder.1", device=ASL, consume=True), "t": {"type": "encoder.target", "slot": 3}},
        {"t.in": "e.delta"},
    )
    await s.feed(InputEvent("encoder", "encoder.1", 1, ASL, 1))
    s.engine.flush_all(s.engine._clock() + 10)
    sent = s.sink.take()
    assert sent and sent[0][0] == "slot" and sent[0][1] == 3


async def test_graph_encoder_click_is_held_and_released_by_owner(make_config):
    s = Setup(
        make_config,
        {"k": ctrl("fix", consume=True), "c": {"type": "encoder.press", "slot": 2}},
        {"c.in": "k.held"},
    )
    await s.feed(key("fix", 1), key("fix", 0))
    assert s.sink.take() == [("press_enc", 2, True, False), ("press_enc", 2, False, False)]


async def test_graph_playback_button_and_fader_use_the_router(make_config):
    s = Setup(
        make_config,
        {
            "k": ctrl("fix", consume=True),
            "b": {"type": "playback.button", "executor": 5, "button": 2, "transport": "web"},
        },
        {"b.in": "k.held"},
    )
    await s.feed(key("fix", 1), key("fix", 0))
    assert s.sink.take() == [
        ("pb_button", "current", 5, 2, True),
        ("pb_button", "current", 5, 2, False),
    ]
    s.bridge.playback_fader("graph:g.p", 2, 7, 0.5)
    assert s.sink.take() == [("pb_fader", 2, 7, 0.5)]


async def test_connection_loss_drops_graph_keys_without_a_frame(make_config):
    s = Setup(
        make_config,
        {"k": ctrl("fix", consume=True), "o": {"type": "ma.hardkey", "hardkey": "SET"}},
        {"o.in": "k.held"},
    )
    await s.feed(key("fix", 1))
    s.sink.take()
    s.graph.connection_lost()
    assert s.sink.take() == []
    await s.feed(key("fix", 0))
    assert s.sink.take() == []  # nothing is left to release


def test_led_of_the_fixed_led_device_waits_for_the_led_output(make_config):
    s = Setup(make_config, {"c": {"type": "input.constant"}}, {})
    s.bridge.led_devices = lambda: {ASL}
    s.bridge.led("graph:g.l", ASL, 3, 5, 100)
    assert s.feedback.leds == []  # no second writer next to ``[led]``
    led = Led()
    s.holder.update({"led": led, "device": ASL})
    s.bridge.resend_leds(ASL)
    assert led.calls == [(3, 5, 100)]
