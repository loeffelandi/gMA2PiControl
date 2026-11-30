from __future__ import annotations

import asyncio
import dataclasses

import pytest

from ma2pi.banks import BankState
from ma2pi.pipeline import process_input
from ma2pi.events import InputEvent
from ma2pi.mapping import MappingEngine
from ma2pi.playback import WAITING_MOVES_MAX, WAITING_TIMEOUT_S, PlaybackRouter


class FakeClient:
    def __init__(self) -> None:
        self.buttons: list[tuple[int, int, int, bool]] = []
        self.faders: list[tuple[int, int, float]] = []

    def playback_button(
        self, page: int, executor: int, button: int, pressed: bool
    ) -> None:
        self.buttons.append((page, executor, button, pressed))

    def playback_fader(self, page: int, executor: int, value: float) -> None:
        self.faders.append((page, executor, value))

    def press(self, keyname: str, hold: bool = False) -> None:
        pass

    def release(self, keyname: str) -> None:
        pass


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def _accelerated_router(make_config, *, accelerated: bool = True):
    config = _config(
        make_config,
        {
            "mc_encoder_1": {
                "page": 1,
                "executor": 1,
                "kind": "fader",
                "accelerated": accelerated,
            }
        },
    )
    client = FakeClient()
    engine = MappingEngine(config, client)
    clock = FakeClock()
    return PlaybackRouter(engine, client, clock=clock), engine, client, clock


def _config(make_config, entries):
    def mutate(data):
        data["mapping"]["playbacks"] = entries

    return make_config(mutate)


def test_router_button_target(make_config):
    config = _config(
        make_config,
        {"mc_click_1": {"page": 2, "executor": 7, "kind": "button", "button": 2}},
    )
    client = FakeClient()
    router = PlaybackRouter(MappingEngine(config, client), client)

    assert router.handle(InputEvent("key", "mc_click_1", 1, "midicraft")) is True
    assert router.handle(InputEvent("key", "mc_click_1", 0, "midicraft")) is True
    assert client.buttons == [(2, 7, 2, True), (2, 7, 2, False)]
    assert client.faders == []


def test_router_fader_target_deduplicates(make_config):
    config = _config(
        make_config,
        {"mc_fader_1": {"page": 1, "executor": 3, "kind": "fader"}},
    )
    client = FakeClient()
    router = PlaybackRouter(MappingEngine(config, client), client)

    assert router.handle(InputEvent("value", "mc_fader_1", 0.5, "midicraft")) is True
    assert router.handle(InputEvent("value", "mc_fader_1", 0.5, "midicraft")) is True
    assert router.handle(InputEvent("value", "mc_fader_1", 0.25, "midicraft")) is True
    assert client.faders == [(1, 3, 0.5), (1, 3, 0.25)]


def test_router_clamps_and_passes_through_unknown_controls(make_config):
    config = _config(
        make_config,
        {"mc_fader_1": {"page": 1, "executor": 3, "kind": "fader"}},
    )
    client = FakeClient()
    router = PlaybackRouter(MappingEngine(config, client), client)

    assert router.handle(InputEvent("value", "mc_fader_1", 2.0, "midicraft")) is True
    assert client.faders == [(1, 3, 1.0)]
    assert router.handle(InputEvent("key", "asl_bank", 1, "asl")) is False


def test_router_rejects_mismatched_event_kind(make_config, caplog):
    config = _config(
        make_config,
        {"mc_click_1": {"page": 1, "executor": 1, "kind": "button"}},
    )
    client = FakeClient()
    router = PlaybackRouter(MappingEngine(config, client), client)

    assert router.handle(InputEvent("value", "mc_click_1", 0.5, "midicraft")) is True
    assert router.handle(InputEvent("value", "mc_click_1", 0.6, "midicraft")) is True
    assert client.buttons == []
    assert caplog.text.count("erwartet einen Tastenwert") == 1


def test_router_slow_encoder_movement_stays_one_to_one(make_config):
    router, _, client, clock = _accelerated_router(make_config)
    assert router.handle(InputEvent("value", "mc_encoder_1", 0.0, "midicraft")) is True
    clock.now += 0.5
    assert router.handle(InputEvent("value", "mc_encoder_1", 1 / 127, "midicraft")) is True
    clock.now += 0.5
    assert router.handle(InputEvent("value", "mc_encoder_1", 2 / 127, "midicraft")) is True
    assert [value for _, _, value in client.faders] == pytest.approx(
        [0.0, 1 / 127, 2 / 127]
    )


def test_router_fast_encoder_movement_is_amplified(make_config):
    router, _, client, clock = _accelerated_router(make_config)
    router.handle(InputEvent("value", "mc_encoder_1", 0.0, "midicraft"))
    clock.now += 0.01
    router.handle(InputEvent("value", "mc_encoder_1", 1 / 127, "midicraft"))
    clock.now += 0.01
    router.handle(InputEvent("value", "mc_encoder_1", 2 / 127, "midicraft"))

    assert client.faders[-1][2] > 2 / 127
    assert client.faders[-1][2] == pytest.approx(2.875 / 127)


def test_router_encoder_without_opt_in_stays_raw(make_config):
    router, _, client, clock = _accelerated_router(make_config, accelerated=False)
    router.handle(InputEvent("value", "mc_encoder_1", 0.0, "midicraft"))
    clock.now += 0.01
    router.handle(InputEvent("value", "mc_encoder_1", 1 / 127, "midicraft"))
    clock.now += 0.01
    router.handle(InputEvent("value", "mc_encoder_1", 2 / 127, "midicraft"))

    assert client.faders[-1][2] == pytest.approx(2 / 127)


def test_router_acceleration_is_per_control(make_config):
    config = _config(
        make_config,
        {
            "mc_encoder_1": {
                "page": 1,
                "executor": 1,
                "kind": "fader",
                "accelerated": True,
            },
            "mc_encoder_2": {
                "page": 1,
                "executor": 2,
                "kind": "fader",
                "accelerated": True,
            },
        },
    )
    client = FakeClient()
    clock = FakeClock()
    router = PlaybackRouter(MappingEngine(config, client), client, clock=clock)

    router.handle(InputEvent("value", "mc_encoder_1", 0.0, "midicraft"))
    clock.now += 0.01
    router.handle(InputEvent("value", "mc_encoder_1", 1 / 127, "midicraft"))
    clock.now += 0.01
    router.handle(InputEvent("value", "mc_encoder_1", 2 / 127, "midicraft"))

    router.handle(InputEvent("value", "mc_encoder_2", 0.0, "midicraft"))
    clock.now += 0.5
    router.handle(InputEvent("value", "mc_encoder_2", 1 / 127, "midicraft"))

    fast = [value for _, executor, value in client.faders if executor == 1][-1]
    slow = [value for _, executor, value in client.faders if executor == 2][-1]
    assert fast > slow


def test_router_resets_acceleration_on_config_change(make_config):
    router, engine, client, clock = _accelerated_router(make_config)
    config = engine.config
    router.handle(InputEvent("value", "mc_encoder_1", 0.0, "midicraft"))
    clock.now += 0.01
    router.handle(InputEvent("value", "mc_encoder_1", 1 / 127, "midicraft"))

    mapping = dataclasses.replace(
        config.mapping, playbacks=dict(config.mapping.playbacks)
    )
    engine.config = dataclasses.replace(config, mapping=mapping)
    clock.now += 0.01
    router.handle(InputEvent("value", "mc_encoder_1", 0.7, "midicraft"))

    assert client.faders[-1][2] == pytest.approx(0.7)


def test_router_accelerated_encoder_reaches_both_ends(make_config):
    router, _, client, clock = _accelerated_router(make_config)
    for step in range(128):
        clock.now = step * 0.01
        router.handle(InputEvent("value", "mc_encoder_1", step / 127, "midicraft"))
    assert client.faders[-1][2] == pytest.approx(1.0)

    for step in range(126, -1, -1):
        clock.now += 0.01
        router.handle(InputEvent("value", "mc_encoder_1", step / 127, "midicraft"))
    assert client.faders[-1][2] == pytest.approx(0.0)


async def test_process_input_gives_playback_precedence(make_config):
    def mutate(data):
        data["mapping"]["playbacks"] = {
            "mc_click_1": {"page": 1, "executor": 1, "kind": "button"}
        }
        data["mapping"]["keys"]["mc_click_1"] = {"hardkey": "STORE"}

    config = make_config(mutate)
    client = FakeClient()

    class StubEngine:
        def __init__(self):
            self.config = config
            self.handled = []

        def handle(self, item):
            self.handled.append(item)

        def release_device(self, device):
            pass

    class StubLearn:
        active = False

    engine = StubEngine()
    router = PlaybackRouter(engine, client)
    queue: asyncio.Queue = asyncio.Queue()
    task = asyncio.create_task(process_input(queue, engine, StubLearn(), None, router))
    try:
        await queue.put(InputEvent("key", "mc_click_1", 1, "midicraft"))
        while not client.buttons:
            await asyncio.sleep(0.005)
        assert client.buttons == [(1, 1, 1, True)]
        assert engine.handled == []

        await queue.put(InputEvent("key", "asl_bank", 1, "asl"))
        while not engine.handled:
            await asyncio.sleep(0.005)
        assert engine.handled == [InputEvent("key", "asl_bank", 1, "asl")]
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


class BankingClient(FakeClient):
    def __init__(self) -> None:
        super().__init__()
        self.commands: list[str] = []

    def command(self, text: str) -> None:
        self.commands.append(text)


def _bank_playback_config(make_config, layer=None):
    def mutate(data):
        data["led"]["enabled"] = False
        data["profiles"]["bank-test"] = {
            "controls": [
                {"id": "bt_fader", "kind": "fader"},
                {"id": "bt_button", "kind": "button"},
                {"id": "bt_encoder", "kind": "encoder"},
            ],
            "banks": [
                {"number": 1, "notes": {"70": "bt_fader", "55": "bt_button", "60": "bt_encoder"}},
                {"number": 2, "notes": {"15": "bt_fader", "55": "bt_button", "10": "bt_encoder"}},
            ],
        }
        data["devices"]["banktest"] = {
            "backend": "midi",
            "vendor_id": 0x04D8,
            "product_id": 0x1234,
            "name_contains": "Bank Test",
            "profile": "bank-test",
        }
        data["mapping"]["playbacks"] = {
            "bt_fader": {"page": 1, "executor": 1, "kind": "fader"},
            "bt_button": {"page": 1, "executor": 10, "kind": "button", "button": 2},
        }
        data["mapping"]["device_banks"] = {
            "banktest": {"bank_size": 5, "2": layer or {}}
        }

    return make_config(mutate)


def _router(make_config, layer=None):
    config = _bank_playback_config(make_config, layer)
    client = BankingClient()
    engine = MappingEngine(config, client)
    return PlaybackRouter(engine, client), client, engine


def test_bank_offset_applies_to_inherited_executor(make_config):
    router, client, _ = _router(make_config)
    assert router.handle(InputEvent("value", "bt_fader", 0.5, "banktest", 2))
    assert client.faders == [(1, 6, 0.5)]


def test_bank_override_wins_without_offset(make_config):
    router, client, _ = _router(
        make_config, {"playbacks": {"bt_fader": {"executor": 20}}}
    )
    assert router.handle(InputEvent("value", "bt_fader", 0.5, "banktest", 2))
    assert client.faders == [(1, 20, 0.5)]


def test_button_number_stays_with_offset(make_config):
    router, client, _ = _router(make_config)
    assert router.handle(InputEvent("key", "bt_button", 1, "banktest", 2))
    assert client.buttons == [(1, 15, 2, True)]


def test_ma_page_binding_disables_offset_and_sends_once(make_config):
    router, client, _ = _router(make_config, {"ma_page": 4})
    assert router.handle(InputEvent("value", "bt_fader", 0.5, "banktest", 2))
    assert client.faders == [(1, 1, 0.5)]
    assert client.commands == ["Page 4"]
    assert router.handle(InputEvent("value", "bt_fader", 0.6, "banktest", 2))
    assert client.commands == ["Page 4"]


def test_partial_bank_override_still_receives_offset(make_config):
    router, client, _ = _router(
        make_config, {"playbacks": {"bt_fader": {"kind": "fader"}}}
    )
    assert router.handle(InputEvent("value", "bt_fader", 0.5, "banktest", 2))
    assert client.faders == [(1, 6, 0.5)]


def test_bank_key_override_takes_precedence_over_global_playback(make_config):
    router, client, _ = _router(
        make_config, {"keys": {"bt_button": {"hardkey": "BLACKOUT"}}}
    )
    assert not router.handle(InputEvent("key", "bt_button", 1, "banktest", 2))
    assert client.buttons == []


def test_playback_button_release_after_bank_switch_and_device_lost(make_config):
    router, client, engine = _router(
        make_config, {"keys": {"bt_button": {"hardkey": "BLACKOUT"}}}
    )
    # Press on Bank 1 (Exec 2) -> switch to Bank 2 -> release still hits Exec 2!
    assert router.handle(InputEvent("key", "bt_button", 1, "banktest", 1)) is True
    assert router.handle(InputEvent("key", "bt_button", 0, "banktest", 2)) is True
    assert client.buttons == [(1, 10, 2, True), (1, 10, 2, False)]

    # Press on Bank 2 (Hardkey BLACKOUT in engine) -> switch to Bank 1 -> release
    # must pass through PlaybackRouter so engine releases BLACKOUT!
    ev_press = InputEvent("key", "bt_button", 1, "banktest", 2)
    assert router.handle(ev_press) is False
    engine.handle(ev_press)
    assert ("banktest", "bt_button") in engine.held
    ev_rel = InputEvent("key", "bt_button", 0, "banktest", 1)
    assert router.handle(ev_rel) is False
    engine.handle(ev_rel)
    assert engine.held == {}

    # DeviceLost releases held playback button
    client.buttons.clear()
    router.handle(InputEvent("key", "bt_button", 1, "banktest", 1))
    router.release_device("banktest")
    assert client.buttons == [(1, 10, 2, True), (1, 10, 2, False)]


class _Levels:
    def __init__(self, page: int, faders: dict[int, float], seen: set[int] = frozenset()) -> None:
        self.page = page
        self.faders = faders
        self.seen_executors = seen


def test_acceleration_separates_banks_and_emits_no_info_log(make_config, caplog):
    router, _, client, clock = _accelerated_router(make_config)
    router.note_snapshot(_Levels(1, {1: 0.35}))
    with caplog.at_level("INFO", logger="ma2pi.playback"):
        router.handle(InputEvent("value", "mc_encoder_1", 1.0, "midicraft-enc", bank=1))
        clock.now += 0.01
        router.handle(InputEvent("value", "mc_encoder_1", 0.2, "midicraft-enc", bank=2))
    assert [value for _, _, value in client.faders] == pytest.approx([1.0])
    clock.now += 0.5
    router.handle(
        InputEvent("value", "mc_encoder_1", 0.2 + 1 / 127, "midicraft-enc", bank=2)
    )
    assert client.faders[-1][2] == pytest.approx(0.35 + 1 / 127)
    assert caplog.records == []


def test_turn_to_the_stop_after_takeover_reaches_full(make_config):
    router, _, client, clock = _accelerated_router(make_config)
    router.note_snapshot(_Levels(1, {1: 0.35}))
    router.handle(InputEvent("value", "mc_encoder_1", 0.2, "midicraft-enc", bank=1))
    router.handle(InputEvent("value", "mc_encoder_1", 0.9, "midicraft-enc", bank=2))
    raw = 0.9
    while raw < 1.0 - 1e-12:
        clock.now += 0.005
        raw = min(1.0, raw + 1 / 127)
        router.handle(InputEvent("value", "mc_encoder_1", raw, "midicraft-enc", bank=2))
    assert client.faders[-1][2] == pytest.approx(1.0)


def test_fast_turn_after_takeover_starts_at_reported_fader(make_config):
    router, _, client, clock = _accelerated_router(make_config)
    router.note_snapshot(_Levels(1, {1: 0.35}))
    router.handle(InputEvent("value", "mc_encoder_1", 0.2, "midicraft-enc", bank=1))
    router.handle(InputEvent("value", "mc_encoder_1", 0.9, "midicraft-enc", bank=2))
    raw = 0.9
    for _ in range(4):
        clock.now += 0.01
        raw += 1 / 127
        router.handle(InputEvent("value", "mc_encoder_1", raw, "midicraft-enc", bank=2))
    assert client.faders[-1][2] > 0.35 + 4 / 127


def test_return_to_a_bank_continues_from_the_adopted_fader(make_config):
    config = _config(
        make_config,
        {
            "mc_encoder_2": {"page": 1, "executor": 7, "kind": "fader"},
        },
    )
    client = FakeClient()
    clock = FakeClock()
    router = PlaybackRouter(MappingEngine(config, client), client, clock=clock)
    router.note_snapshot(_Levels(1, {7: 0.4}))
    router.handle(InputEvent("value", "mc_encoder_2", 0.9, "midicraft-enc", bank=2))
    clock.now += 0.5
    router.handle(InputEvent("value", "mc_encoder_2", 0.9, "midicraft-enc", bank=1))
    clock.now += 0.5
    router.handle(
        InputEvent("value", "mc_encoder_2", 0.9 + 1 / 127, "midicraft-enc", bank=1)
    )
    assert client.faders[-1] == pytest.approx((1, 7, 0.4 + 1 / 127))


def test_fader_and_pot_send_raw_position_on_the_new_bank(make_config):
    config = _config(
        make_config,
        {
            "mc_fader_1": {"page": 1, "executor": 1, "kind": "fader"},
            "mcm_poti_1": {"page": 1, "executor": 1, "kind": "fader"},
        },
    )
    client = FakeClient()
    router = PlaybackRouter(MappingEngine(config, client), client)
    router.note_snapshot(_Levels(1, {1: 0.35}))
    router.handle(InputEvent("value", "mc_fader_1", 0.2, "midicraft-enc", bank=1))
    router.handle(InputEvent("value", "mc_fader_1", 0.8, "midicraft-enc", bank=2))
    router.handle(InputEvent("value", "mcm_poti_1", 0.1, "midicraft-mix", bank=1))
    router.handle(InputEvent("value", "mcm_poti_1", 0.8, "midicraft-mix", bank=2))
    assert [value for _, _, value in client.faders] == pytest.approx([0.2, 0.8, 0.1, 0.8])


def test_missing_fader_sends_nothing_until_the_value_arrives(make_config):
    class RecordingClient(FakeClient):
        def __init__(self) -> None:
            super().__init__()
            self.requests: list[tuple] = []

        def request_playbacks(self, page, start, count, items_type, view) -> None:
            self.requests.append((page, start, count, items_type, view))

    config = _config(
        make_config,
        {
            "mc_encoder_1": {
                "page": 1,
                "executor": 1,
                "kind": "fader",
                "accelerated": True,
            }
        },
    )
    client = RecordingClient()
    clock = FakeClock()
    router = PlaybackRouter(MappingEngine(config, client), client, clock=clock)
    router.handle(InputEvent("value", "mc_encoder_1", 1.0, "midicraft-enc", bank=1))
    router.handle(InputEvent("value", "mc_encoder_1", 0.2, "midicraft-enc", bank=2))
    clock.now += 0.5
    router.handle(
        InputEvent("value", "mc_encoder_1", 0.2 + 1 / 127, "midicraft-enc", bank=2)
    )
    assert [value for _, _, value in client.faders] == pytest.approx([1.0])
    assert client.requests
    router.note_snapshot(_Levels(1, {1: 0.35}))
    assert client.faders[-1][2] == pytest.approx(0.35 + 1 / 127)


def test_answer_without_the_executor_asks_for_the_block_again(make_config):
    class RecordingClient(FakeClient):
        def __init__(self) -> None:
            super().__init__()
            self.requests: list[tuple] = []

        def request_playbacks(self, page, start, count, items_type, view) -> None:
            self.requests.append((page, start, count, items_type, view))

    config = _config(
        make_config,
        {
            "mc_encoder_1": {
                "page": 1,
                "executor": 1,
                "kind": "fader",
                "accelerated": True,
            }
        },
    )
    client = RecordingClient()
    router = PlaybackRouter(MappingEngine(config, client), client)
    router.handle(InputEvent("value", "mc_encoder_1", 0.4, "midicraft-enc", bank=1))
    router.handle(InputEvent("value", "mc_encoder_1", 0.9, "midicraft-enc", bank=2))
    assert len(client.requests) == 1
    router.note_snapshot(_Levels(1, {9: 0.2}))
    assert len(client.requests) == 2
    assert [value for _, _, value in client.faders] == pytest.approx([0.4])

    client.requests.clear()
    router.note_snapshot(_Levels(1, {}, seen={1}))
    assert client.requests == []
    router.handle(InputEvent("value", "mc_encoder_1", 0.9 + 1 / 127, "midicraft-enc", bank=2))
    assert len(client.requests) == 1
    assert [value for _, _, value in client.faders] == pytest.approx([0.4])


def test_connection_loss_drops_waiting_fader_moves(make_config):
    router, _, _client, _clock = _accelerated_router(make_config)
    router.handle(InputEvent("value", "mc_encoder_1", 0.4, "midicraft-enc", bank=1))
    router.handle(InputEvent("value", "mc_encoder_1", 0.9, "midicraft-enc", bank=2))
    router.note_snapshot(_Levels(1, {9: 0.2}))
    assert router._waiting
    assert router._reported
    router.on_connection_lost()
    assert router._waiting == {}
    assert router._reported == {}


def test_unreported_executor_keeps_a_bounded_move_list(make_config):
    router, _, client, clock = _accelerated_router(make_config)
    router.handle(InputEvent("value", "mc_encoder_1", 0.2, "midicraft-enc", bank=1))
    router.handle(InputEvent("value", "mc_encoder_1", 0.4, "midicraft-enc", bank=2))
    key = ("midicraft-enc", 2, "mc_encoder_1")
    assert key in router._waiting
    for step in range(WAITING_MOVES_MAX + 40):
        clock.now += 0.02
        raw = min(0.99, 0.4 + (step + 1) / 10000)
        router.handle(InputEvent("value", "mc_encoder_1", raw, "midicraft-enc", bank=2))
    assert len(router._waiting[key].moves) == WAITING_MOVES_MAX
    router.note_snapshot(_Levels(1, {1: 0.35}))
    assert key not in router._waiting
    assert client.faders


def test_unanswered_fader_wait_expires(make_config):
    class RecordingClient(FakeClient):
        def __init__(self) -> None:
            super().__init__()
            self.requests: list[tuple] = []

        def request_playbacks(self, page, start, count, items_type, view) -> None:
            self.requests.append((page, start, count, items_type, view))

    config = _config(
        make_config,
        {
            "mc_encoder_1": {
                "page": 1,
                "executor": 1,
                "kind": "fader",
                "accelerated": True,
            }
        },
    )
    client = RecordingClient()
    clock = FakeClock()
    router = PlaybackRouter(MappingEngine(config, client), client, clock=clock)
    router.handle(InputEvent("value", "mc_encoder_1", 0.4, "midicraft-enc", bank=1))
    router.handle(InputEvent("value", "mc_encoder_1", 0.9, "midicraft-enc", bank=2))
    assert len(client.requests) == 1
    clock.now += WAITING_TIMEOUT_S + 0.1
    router.note_snapshot(_Levels(1, {9: 0.2}))
    assert router._waiting == {}
    assert len(client.requests) == 1


def _recording_router(make_config, clock=None):
    class RecordingClient(FakeClient):
        def __init__(self) -> None:
            super().__init__()
            self.requests: list[tuple] = []

        def request_playbacks(self, page, start, count, items_type, view) -> None:
            self.requests.append((page, start, count, items_type, view))

    config = _config(
        make_config,
        {
            "mc_encoder_1": {
                "page": 1,
                "executor": 1,
                "kind": "fader",
                "accelerated": True,
            }
        },
    )
    client = RecordingClient()
    router = PlaybackRouter(MappingEngine(config, client), client, clock=clock)
    return router, client


def test_turn_after_expired_wait_sends_nothing_and_does_not_ask_again(make_config):
    clock = FakeClock()
    router, client = _recording_router(make_config, clock)
    router.handle(InputEvent("value", "mc_encoder_1", 0.4, "midicraft-enc", bank=1))
    router.handle(InputEvent("value", "mc_encoder_1", 0.9, "midicraft-enc", bank=2))
    sent = list(client.faders)
    clock.now += WAITING_TIMEOUT_S + 0.1
    router.handle(InputEvent("value", "mc_encoder_1", 0.95, "midicraft-enc", bank=2))
    router.handle(InputEvent("value", "mc_encoder_1", 0.2, "midicraft-enc", bank=2))
    assert client.faders == sent
    assert len(client.requests) == 1


def test_value_after_expired_wait_is_the_baseline(make_config):
    clock = FakeClock()
    router, client = _recording_router(make_config, clock)
    router.handle(InputEvent("value", "mc_encoder_1", 0.4, "midicraft-enc", bank=1))
    router.handle(InputEvent("value", "mc_encoder_1", 0.9, "midicraft-enc", bank=2))
    clock.now += WAITING_TIMEOUT_S + 0.1
    router.handle(InputEvent("value", "mc_encoder_1", 0.95, "midicraft-enc", bank=2))
    router.note_snapshot(_Levels(1, {1: 0.35}))
    before = len(client.faders)
    router.handle(InputEvent("value", "mc_encoder_1", 0.95, "midicraft-enc", bank=2))
    assert len(client.faders) == before
    router.handle(
        InputEvent("value", "mc_encoder_1", 0.95 + 1 / 127, "midicraft-enc", bank=2)
    )
    assert client.faders[-1][2] == pytest.approx(0.35 + 1 / 127)


def test_value_before_timeout_replays_kept_moves(make_config):
    clock = FakeClock()
    router, client = _recording_router(make_config, clock)
    router.handle(InputEvent("value", "mc_encoder_1", 1.0, "midicraft-enc", bank=1))
    router.handle(InputEvent("value", "mc_encoder_1", 0.2, "midicraft-enc", bank=2))
    clock.now += 0.5
    router.handle(
        InputEvent("value", "mc_encoder_1", 0.2 + 1 / 127, "midicraft-enc", bank=2)
    )
    assert [value for _, _, value in client.faders] == pytest.approx([1.0])
    router.note_snapshot(_Levels(1, {1: 0.35}))
    assert client.faders[-1][2] == pytest.approx(0.35 + 1 / 127)


def test_slow_step_from_a_distant_knob_stays_one_detent(make_config):
    router, _, client, clock = _accelerated_router(make_config)
    router.note_snapshot(_Levels(1, {1: 0.35}))
    router.handle(InputEvent("value", "mc_encoder_1", 0.2, "midicraft-enc", bank=1))
    router.handle(InputEvent("value", "mc_encoder_1", 0.9, "midicraft-enc", bank=2))
    clock.now += 0.5
    router.handle(
        InputEvent("value", "mc_encoder_1", 0.9 + 1 / 127, "midicraft-enc", bank=2)
    )
    assert client.faders[-1][2] == pytest.approx(0.35 + 1 / 127)


def _software_enc(data):
    data["mapping"]["playbacks"]["mc_encoder_1"]["page"] = 1
    data["mapping"].setdefault("device_banks", {})["midicraft-enc"] = {
        "software_banks": True,
        "bank_size": 10,
    }


def test_software_bank_change_sends_nothing_and_the_next_turn_is_a_delta(make_config):
    config = make_config(_software_enc)
    client = FakeClient()
    clock = FakeClock()
    router = PlaybackRouter(MappingEngine(config, client), client, clock=clock)
    banks = BankState(config)
    banks.add_listener(router.bank_changed)
    router.note_snapshot(_Levels(1, {16: 0.35}))
    router.handle(InputEvent("value", "mc_encoder_1", 0.5, "midicraft-enc", bank=1))
    assert banks.set("midicraft-enc", 2)
    assert [value for _, _, value in client.faders] == pytest.approx([0.5])
    clock.now += 0.5
    router.handle(
        InputEvent("value", "mc_encoder_1", 0.5 + 1 / 127, "midicraft-enc", bank=2)
    )
    assert client.faders[-1][2] == pytest.approx(0.35 + 1 / 127)


async def test_hardware_bank_message_is_the_anchor_and_is_not_sent(make_config):
    config = make_config(_software_enc)
    client = FakeClient()
    clock = FakeClock()
    engine = MappingEngine(config, client)
    router = PlaybackRouter(engine, client, clock=clock)
    banks = BankState(config)
    banks.add_listener(router.bank_changed)
    router.note_snapshot(_Levels(1, {16: 0.4}))

    class StubLearn:
        active = False

    queue: asyncio.Queue = asyncio.Queue()
    task = asyncio.create_task(
        process_input(queue, engine, StubLearn(), None, router, banks=banks)
    )
    try:
        await queue.put(InputEvent("value", "mc_encoder_1", 0.9, "midicraft-enc", bank=2))
        for _ in range(50):
            if banks.active("midicraft-enc") == 2:
                break
            await asyncio.sleep(0.01)
        assert banks.active("midicraft-enc") == 2
        assert client.faders == []
        clock.now += 0.5
        await queue.put(
            InputEvent("value", "mc_encoder_1", 0.9 + 1 / 127, "midicraft-enc", bank=2)
        )
        for _ in range(50):
            if client.faders:
                break
            await asyncio.sleep(0.01)
        assert client.faders[-1][2] == pytest.approx(0.4 + 1 / 127)
    finally:
        task.cancel()


def test_unpaired_key_up_after_connection_loss_sends_no_orphan_release(make_config):
    router, client, _ = _router(make_config, {"ma_page": 4})
    router.handle(InputEvent("key", "bt_button", 1, "banktest", 1))
    assert len(client.buttons) == 1
    router.on_connection_lost()
    client.buttons.clear()
    client.commands.clear()

    # Physical key release arrives after session reset -> must NOT send release or Page!
    assert router.handle(InputEvent("key", "bt_button", 0, "banktest", 2)) is True
    assert client.buttons == []
    assert client.commands == []


# --- Kombinierte (breite) Executoren -------------------------------------


def _combined_router(make_config, entries, topology):
    config = _config(make_config, entries)
    client = FakeClient()
    router = PlaybackRouter(MappingEngine(config, client), client, topology=topology)
    return router, client


def _floating_topology(page: int = 2):
    from ma2pi.topology import REGION_FLOATING, ExecutorTopology

    topology = ExecutorTopology()
    present = [n for n in range(101, 121) if n != 115]
    topology.update(page, REGION_FLOATING, {114: 2}, present, range(101, 121))
    return topology


def test_covered_floating_slot_presses_the_leading_executor(make_config):
    router, client = _combined_router(
        make_config,
        {"mc_click_1": {"page": 2, "executor": 115, "kind": "button", "button": 1}},
        _floating_topology(),
    )

    assert router.handle(InputEvent("key", "mc_click_1", 1, "midicraft")) is True
    assert router.handle(InputEvent("key", "mc_click_1", 0, "midicraft")) is True
    # Exec 114 is the lead, the Floating tile has a single button (buttonId 0).
    assert client.buttons == [(2, 114, 1, True), (2, 114, 1, False)]


def test_covered_slot_ignores_the_mapped_button_number(make_config):
    router, client = _combined_router(
        make_config,
        {"mc_click_1": {"page": 2, "executor": 115, "kind": "button", "button": 3}},
        _floating_topology(),
    )

    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    router.handle(InputEvent("key", "mc_click_1", 0, "midicraft"))

    assert client.buttons == [(2, 114, 1, True), (2, 114, 1, False)]


def test_release_follows_the_pressed_target_after_topology_change(make_config):
    from ma2pi.topology import REGION_FLOATING

    topology = _floating_topology()
    router, client = _combined_router(
        make_config,
        {"mc_click_1": {"page": 2, "executor": 115, "kind": "button", "button": 1}},
        topology,
    )

    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    topology.update(2, REGION_FLOATING, {}, range(101, 121), range(101, 121))
    router.handle(InputEvent("key", "mc_click_1", 0, "midicraft"))

    assert client.buttons == [(2, 114, 1, True), (2, 114, 1, False)]


def test_lead_and_uncovered_floating_slots_are_unchanged(make_config):
    router, client = _combined_router(
        make_config,
        {
            "mc_click_1": {"page": 2, "executor": 114, "kind": "button", "button": 1},
            "mc_click_2": {"page": 2, "executor": 116, "kind": "button", "button": 1},
        },
        _floating_topology(),
    )

    for control in ("mc_click_1", "mc_click_2"):
        router.handle(InputEvent("key", control, 1, "midicraft"))
        router.handle(InputEvent("key", control, 0, "midicraft"))

    assert client.buttons == [
        (2, 114, 1, True),
        (2, 114, 1, False),
        (2, 116, 1, True),
        (2, 116, 1, False),
    ]


def test_unknown_topology_sends_the_mapped_executor(make_config):
    from ma2pi.topology import ExecutorTopology

    router, client = _combined_router(
        make_config,
        {"mc_click_1": {"page": 2, "executor": 115, "kind": "button", "button": 1}},
        ExecutorTopology(),
    )

    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    router.handle(InputEvent("key", "mc_click_1", 0, "midicraft"))

    assert client.buttons == [(2, 115, 1, True), (2, 115, 1, False)]


def test_other_page_is_not_redirected(make_config):
    router, client = _combined_router(
        make_config,
        {"mc_click_1": {"page": 3, "executor": 115, "kind": "button", "button": 1}},
        _floating_topology(page=2),
    )

    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))

    assert client.buttons == [(3, 115, 1, True)]


def test_covered_fader_slot_keeps_its_own_executor(make_config):
    from ma2pi.topology import REGION_FADER, ExecutorTopology

    # Page 3, Exec 6 (1-based) is two wide in the fader view; Exec 7 is covered.
    topology = ExecutorTopology()
    topology.update(3, REGION_FADER, {6: 2}, [5, 6, 8, 9, 10], range(6, 11))
    router, client = _combined_router(
        make_config,
        {
            "mc_click_1": {"page": 3, "executor": 7, "kind": "button", "button": 3},
            "mc_encoder_1": {"page": 3, "executor": 7, "kind": "fader"},
        },
        topology,
    )

    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    router.handle(InputEvent("key", "mc_click_1", 0, "midicraft"))
    router.handle(InputEvent("value", "mc_encoder_1", 0.5, "midicraft"))

    assert client.buttons == [(3, 7, 3, True), (3, 7, 3, False)]
    assert client.faders == [(3, 7, 0.5)]


def test_router_without_topology_is_unchanged(make_config):
    config = _config(
        make_config,
        {"mc_click_1": {"page": 2, "executor": 115, "kind": "button", "button": 1}},
    )
    client = FakeClient()
    router = PlaybackRouter(MappingEngine(config, client), client)

    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))

    assert client.buttons == [(2, 115, 1, True)]


def test_combined_executors_off_sends_the_mapped_executor(make_config):
    def mutate(data):
        data["mapping"]["playbacks"] = {
            "mc_click_1": {"page": 2, "executor": 115, "kind": "button", "button": 1}
        }
        data["mapping"]["combined_executors"] = "off"

    config = make_config(mutate)
    client = FakeClient()
    router = PlaybackRouter(
        MappingEngine(config, client), client, topology=_floating_topology()
    )

    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    router.handle(InputEvent("key", "mc_click_1", 0, "midicraft"))

    assert client.buttons == [(2, 115, 1, True), (2, 115, 1, False)]


# --- MIDI-Remote-Transport ---------------------------------------------------


class FakeMidi:
    def __init__(self) -> None:
        self.connected = True
        self.synced: set[tuple] = set()
        self.notes: list[tuple] = []
        self.addresses: dict[tuple, object] = {}

    def is_synced(self, key) -> bool:
        return key in self.synced

    def address(self, key):
        return self.addresses.get(key)

    def press(self, key, pressed: bool) -> bool:
        if not self.connected or key not in self.synced:
            return False
        self.notes.append((*key, pressed))
        return True


def _midi_router(make_config, entries, *, topology=None, midi=None):
    def mutate(data):
        data["mapping"]["playbacks"] = entries
        data["midi_remote"] = {"enabled": True}

    config = make_config(mutate)
    client = FakeClient()
    midi = midi if midi is not None else FakeMidi()
    router = PlaybackRouter(
        MappingEngine(config, client), client, topology=topology, midi=midi
    )
    return router, client, midi


def test_midi_button_goes_to_midi_and_fader_stays_web(make_config):
    router, client, midi = _midi_router(
        make_config,
        {
            "mc_click_1": {"page": 2, "executor": 7, "kind": "button", "button": 2},
            "mc_fader_1": {"page": 2, "executor": 8, "kind": "fader"},
            "mc_click_2": {"page": 2, "executor": 9, "kind": "button", "transport": "web"},
        },
    )
    midi.synced = {(2, 7, 2)}
    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    router.handle(InputEvent("key", "mc_click_1", 0, "midicraft"))
    router.handle(InputEvent("value", "mc_fader_1", 0.5, "midicraft"))
    router.handle(InputEvent("key", "mc_click_2", 1, "midicraft"))
    assert midi.notes == [(2, 7, 2, True), (2, 7, 2, False)]
    assert client.buttons == [(2, 9, 1, True)]
    assert client.faders == [(2, 8, 0.5)]


def test_midi_button_on_current_page(make_config):
    router, client, midi = _midi_router(
        make_config,
        {"mc_click_1": {"page": "current", "executor": 3, "kind": "button"}},
    )
    midi.synced = {("current", 3, 1)}
    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    assert midi.notes == [("current", 3, 1, True)]
    assert client.buttons == []


def test_midi_covered_slot_is_not_redirected(make_config):
    router, client, midi = _midi_router(
        make_config,
        {"mc_click_1": {"page": 2, "executor": 115, "kind": "button", "button": 1}},
        topology=_floating_topology(),
    )
    midi.synced = {(2, 115, 1)}
    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    assert midi.notes == [(2, 115, 1, True)]


def test_midi_follows_bank_offset(make_config):
    def mutate(data):
        data["midi_remote"] = {"enabled": True, "channels": [15, 16]}

    config = _bank_playback_config(make_config)
    config = dataclasses.replace(
        config, midi_remote=make_config(mutate).midi_remote
    )
    client = BankingClient()
    midi = FakeMidi()
    midi.synced = {(1, 15, 2)}
    router = PlaybackRouter(MappingEngine(config, client), client, midi=midi)
    router.handle(InputEvent("key", "bt_button", 1, "banktest", 2))
    router.handle(InputEvent("key", "bt_button", 0, "banktest", 1))
    assert midi.notes == [(1, 15, 2, True), (1, 15, 2, False)]
    assert client.buttons == []


def test_unavailable_midi_target_is_dropped_with_one_warning(make_config, caplog):
    router, client, midi = _midi_router(
        make_config,
        {"mc_click_1": {"page": 2, "executor": 7, "kind": "button"}},
    )
    midi.synced = {(2, 7, 1)}
    midi.connected = False
    with caplog.at_level("WARNING", logger="ma2pi.playback"):
        for _ in range(3):
            router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
            router.handle(InputEvent("key", "mc_click_1", 0, "midicraft"))
    assert client.buttons == []
    assert midi.notes == []
    warnings = [record.getMessage() for record in caplog.records]
    assert warnings == ["Executor 2.7 Button 1 verworfen: RTP-MIDI-Sitzung getrennt"]

    # Back up: sends again; the next outage warns again.
    midi.connected = True
    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    router.handle(InputEvent("key", "mc_click_1", 0, "midicraft"))
    midi.synced = set()
    caplog.clear()
    with caplog.at_level("WARNING", logger="ma2pi.playback"):
        router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    assert midi.notes == [(2, 7, 1, True), (2, 7, 1, False)]
    assert [record.getMessage() for record in caplog.records] == [
        "Executor 2.7 Button 1 verworfen: MIDI-Remote in der MA nicht abgeglichen"
    ]


def test_unsynced_midi_button_goes_out_over_the_web_remote(make_config, caplog):
    """The session is up and the address is known; the MA table has not caught up."""

    router, client, midi = _midi_router(
        make_config,
        {"mc_click_1": {"page": 2, "executor": 7, "kind": "button"}},
    )
    midi.addresses[(2, 7, 1)] = object()
    midi.synced = set()
    with caplog.at_level("WARNING", logger="ma2pi.playback"):
        router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
        # The table catches up before the release; the pair still stays on the web remote.
        midi.synced = {(2, 7, 1)}
        router.handle(InputEvent("key", "mc_click_1", 0, "midicraft"))
    assert midi.notes == []
    assert client.buttons == [(2, 7, 1, True), (2, 7, 1, False)]
    assert [record.getMessage() for record in caplog.records] == []

    # The next press, now synced, uses MIDI again.
    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    router.handle(InputEvent("key", "mc_click_1", 0, "midicraft"))
    assert midi.notes == [(2, 7, 1, True), (2, 7, 1, False)]
    assert client.buttons == [(2, 7, 1, True), (2, 7, 1, False)]


def test_midi_button_without_address_or_session_is_still_dropped(make_config, caplog):
    entries = {"mc_click_1": {"page": 2, "executor": 7, "kind": "button"}}

    router, client, midi = _midi_router(make_config, entries)
    midi.addresses[(2, 7, 1)] = object()
    midi.connected = False
    with caplog.at_level("WARNING", logger="ma2pi.playback"):
        router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    assert client.buttons == []
    assert midi.notes == []
    assert [record.getMessage() for record in caplog.records] == [
        "Executor 2.7 Button 1 verworfen: RTP-MIDI-Sitzung getrennt"
    ]

    router, client, midi = _midi_router(make_config, entries)
    caplog.clear()
    with caplog.at_level("WARNING", logger="ma2pi.playback"):
        router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    assert client.buttons == []
    assert [record.getMessage() for record in caplog.records] == [
        "Executor 2.7 Button 1 verworfen: MIDI-Remote in der MA nicht abgeglichen"
    ]


def test_midi_release_survives_web_session_loss(make_config):
    router, client, midi = _midi_router(
        make_config,
        {"mc_click_1": {"page": 2, "executor": 7, "kind": "button"}},
    )
    midi.synced = {(2, 7, 1)}
    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    router.on_connection_lost()
    router.handle(InputEvent("key", "mc_click_1", 0, "midicraft"))
    assert midi.notes == [(2, 7, 1, True), (2, 7, 1, False)]


def test_cleanup_releases_midi_even_without_web_session(make_config):
    router, client, midi = _midi_router(
        make_config,
        {"mc_click_1": {"page": 2, "executor": 7, "kind": "button"}},
    )
    midi.synced = {(2, 7, 1)}
    router.handle(InputEvent("key", "mc_click_1", 1, "midicraft"))
    router.cleanup(send=False)
    assert midi.notes == [(2, 7, 1, True), (2, 7, 1, False)]
