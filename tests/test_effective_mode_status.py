"""Status reports the fixed mode, the held modifier and the effective mode apart."""

from __future__ import annotations

import pytest

from ma2pi.ma2_client import Ma2Client
from ma2pi.mapping import MappingEngine
from ma2pi.snapshots import status_snapshot

from .conftest import NullSink
from .test_mapping import key


class Led:
    def __init__(self) -> None:
        self.modes: list[bool] = []

    def set_mode_color(self, screen_mode: bool) -> None:
        self.modes.append(screen_mode)

    def set_nipple(self, pressed: bool) -> None:
        pass


@pytest.fixture
def wired(make_config):
    config = make_config()
    client = Ma2Client(config)
    engine = MappingEngine(config, NullSink(), clock=lambda: 0.0)
    engine.screen_modifier_hook = client.set_screen_modifier
    led = Led()
    client.set_led(led)
    return config, client, engine, led


def _mode(client: Ma2Client) -> tuple[bool, bool, bool]:
    snap = status_snapshot(client)
    return snap["screen_mode"], snap["screen_modifier_held"], snap["screen_encoder_active"]


def test_idle_state_is_attribute_mode(wired):
    _, client, _, _ = wired
    assert _mode(client) == (False, False, False)


def test_momentary_press_and_release(wired):
    _, client, engine, led = wired
    engine.handle(key("ma", 1))
    assert _mode(client) == (False, True, True)
    assert led.modes == [True]  # the mode LED turns green
    engine.handle(key("ma", 0))
    assert _mode(client) == (False, False, False)
    assert led.modes == [True, False]


def test_fixed_mode_and_modifier_are_reported_apart(wired):
    _, client, engine, led = wired
    client._toggle_screen_mode()
    assert _mode(client) == (True, False, True)
    engine.handle(key("ma", 1))
    assert _mode(client) == (True, True, True)
    engine.handle(key("ma", 0))
    assert _mode(client) == (True, False, True)  # the fixed mode keeps the LED green


async def test_connection_loss_releases_the_momentary_mode(wired):
    _, client, engine, led = wired
    client._session = 3
    client._authenticated = True
    engine.handle(key("ma", 1))
    assert client.screen_modifier_held
    await client._handle_disconnect("test")
    assert _mode(client) == (False, False, False)
    assert led.modes[-1] is False


def test_cleanup_resets_the_mode(wired):
    _, client, engine, _ = wired
    engine.handle(key("ma", 1))
    engine.cleanup()
    assert _mode(client) == (False, False, False)


def test_config_swap_resets_the_mode(wired, make_config):
    _, client, engine, led = wired
    engine.handle(key("ma", 1))
    new = make_config(lambda data: data["mapping"].setdefault("screen_mode", {}).update(momentary="none"))
    engine.cleanup()
    engine.swap_config(new)
    client.apply_config(new)
    assert _mode(client) == (False, False, False)
    engine.handle(key("ma", 1))
    assert _mode(client) == (False, False, False)


def test_apply_config_alone_also_releases_the_modifier(wired, make_config):
    config, client, engine, led = wired
    engine.handle(key("ma", 1))
    client.apply_config(make_config())
    assert not client.screen_modifier_held
    assert led.modes[-1] is False


def test_status_reports_the_resolved_bindings(wired, make_config):
    config, client, _, _ = wired
    assert status_snapshot(client)["bindings"] == {
        "momentary": "ma",
        "fine": "asl_button_2",
        "nipple": "asl_button_3",
    }
    client.apply_config(
        make_config(
            lambda data: (
                data["mapping"].setdefault("screen_mode", {}).update(momentary="asl_click_1"),
                data["led"].update(fine_control="none", nipple_control="fix"),
            )
        )
    )
    assert status_snapshot(client)["bindings"] == {
        "momentary": "asl_click_1",
        "fine": None,
        "nipple": "fix",
    }
