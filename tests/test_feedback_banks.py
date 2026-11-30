"""LED feedback with software banks: shown bank only, bank indicator, no refresh."""

from __future__ import annotations

import pytest

from ma2pi.banks import BankState
from ma2pi.events import InputEvent
from ma2pi.feedback import ExecutorFeedback
from ma2pi.feedback.encoders import palette_index
from ma2pi.feedback.overlay import controls_in_column
from ma2pi.feedback.targets import build_dark_leds, build_feedback_targets

from .test_feedback import FakeClient, FakeClock, FakeMidi, drain
from .test_feedback import make_config  # noqa: F401  (fixture)

ENC = "midicraft-enc"


def _software(extra=None):
    def mutate(data):
        data["mapping"].setdefault("device_banks", {})[ENC] = {
            "software_banks": True,
            "bank_size": 10,
        }
        if extra is not None:
            extra(data)

    return mutate


def _bank2_notes(data):
    data["profiles"][ENC]["banks"][1]["notes"] = {"10": "mc_row1_1", "11": "mc_row1_2"}


def _setup(make_config, extra=None):
    config = make_config(_software(extra))
    clock = FakeClock()
    midi = FakeMidi(clock=clock)
    feedback = ExecutorFeedback(config, FakeClient([]), midi, clock=clock)
    banks = BankState(config)
    feedback.set_banks(banks)
    banks.add_listener(feedback.bank_changed)
    feedback._sync_devices()
    return feedback, banks, midi, clock


def _frames(feedback, notes, state_of, channel=1):
    encoder = feedback._encoders[ENC]
    return {encoder.frame(channel, note, state_of(note)) for note in notes}


def _sent(midi):
    return [data for _, data in midi.sent]


def test_refresh_code_is_gone():
    assert not hasattr(ExecutorFeedback, "_queue_refresh")
    assert not hasattr(ExecutorFeedback, "_refresh_out")


def test_targets_follow_the_active_bank_on_the_shown_channel(make_config):
    config = make_config(_software())
    banks = BankState(config)
    banks.set(ENC, 2)
    targets, _ = build_feedback_targets(config, banks)
    by_control = {t.control: t for t in targets}
    assert by_control["mc_row1_1"].executor == 11
    assert {t.channel for t in targets} == {1}
    assert all(led.channel == 1 for led in build_dark_leds(config, targets, banks))


def test_hardware_switch_moves_targets_to_the_new_channel(make_config):
    config = make_config(_software(_bank2_notes))
    banks = BankState(config)
    banks.set(ENC, 3)
    # the device itself switched to bank 2: shown and active follow
    banks.retag(InputEvent("value", "mc_fader_1", 0.5, ENC, 2))
    targets, _ = build_feedback_targets(config, banks)
    assert {t.channel for t in targets} == {2}
    assert next(t for t in targets if t.control == "mc_row1_1").executor == 11


def test_column_of_the_layout(make_config):
    layout = make_config(_software()).layouts[ENC]
    assert controls_in_column(layout, 2) == {
        "mc_encoder_2", "mc_click_2", "mc_row1_2", "mc_fader_2", "mc_row2_2", "mc_row3_2",
    }
    assert controls_in_column(layout, 6) == frozenset()
    assert controls_in_column(None, 1) == frozenset()


def test_bank_switch_lights_the_column_then_returns(make_config):
    feedback, banks, midi, clock = _setup(make_config)
    feedback._queue_dark()
    drain(feedback, clock)  # initial dark LEDs
    midi.sent.clear()

    banks.set(ENC, 2)
    drain(feedback, clock)
    magenta = palette_index("magenta")
    encoder = feedback._encoders[ENC]
    on = encoder.state(True, magenta, "dark", magenta)
    sent = _sent(midi)
    # column 2 of the three button rows: notes 66, 76 and 81
    for note in (66, 76, 81):
        assert encoder.frame(1, note, on) in sent
    # the other keys of the rows are explicitly dark
    assert encoder.frame(1, 65, encoder.off()) in sent
    assert encoder.frame(1, 67, encoder.off()) in sent

    midi.sent.clear()
    clock.now += 2.5
    feedback._expire_overlays()
    drain(feedback, clock)
    # back to the wish (dark): the three column keys are sent again, nothing is lit
    assert encoder.frame(1, 66, on) not in _sent(midi)
    assert not feedback._overlays


def test_indicator_does_not_overwrite_the_wish_behind_it(make_config):
    feedback, banks, midi, clock = _setup(make_config)
    feedback._queue_dark()
    drain(feedback, clock)
    banks.set(ENC, 2)
    encoder = feedback._encoders[ENC]
    running = encoder.state(True, palette_index("red"), "dark", 0)
    # a poll answer arrives while the indicator is on
    feedback._set_led(ENC, 1, 66, running)
    drain(feedback, clock)
    assert encoder.frame(1, 66, running) not in _sent(midi)
    midi.sent.clear()
    clock.now += 2.5
    feedback._expire_overlays()
    drain(feedback, clock)
    assert encoder.frame(1, 66, running) in _sent(midi)


def test_new_switch_replaces_the_indicator(make_config):
    feedback, banks, midi, clock = _setup(make_config)
    banks.set(ENC, 2)
    banks.set(ENC, 3)
    overlay = feedback._overlays[ENC]
    magenta_notes = {note for (_, note) in overlay.lit}
    assert magenta_notes == {67, 77, 82}


def test_indicator_off_with_zero_ms(make_config):
    def extra(data):
        data["feedback"]["bank_indicator_ms"] = 0

    feedback, banks, midi, clock = _setup(make_config, extra)
    banks.set(ENC, 2)
    assert not feedback._overlays


def test_bank_beyond_the_columns_shows_no_indicator(make_config):
    feedback, banks, midi, clock = _setup(make_config)
    banks.set(ENC, 6)
    assert not feedback._overlays


def test_bank_change_polls_right_away(make_config):
    feedback, banks, midi, clock = _setup(make_config)
    feedback._poll_now.clear()
    banks.set(ENC, 2)
    assert feedback._poll_now.is_set()
    # the LED blocks now ask for the executors of bank 2
    starts = {block.start for block in feedback._blocks.values()}
    assert 10 in starts


def test_hardware_switch_drops_the_lit_cache_of_the_device(make_config):
    feedback, banks, midi, clock = _setup(make_config, _bank2_notes)
    feedback._last[(ENC, 1, 65)] = feedback._encoders[ENC].off()

    banks.retag(InputEvent("value", "mc_fader_1", 0.5, ENC, 2))
    assert not any(key[0] == ENC for key in feedback._last)
    assert {t.channel for t in feedback.targets} == {2}


def test_wait_cycle_returns_at_once_after_a_bank_change(make_config):
    import asyncio

    feedback, banks, midi, clock = _setup(make_config)
    slept = []

    async def sleep(delay):
        slept.append(delay)
        await asyncio.sleep(3600)

    feedback._sleep = sleep

    async def scenario():
        banks.set(ENC, 2)
        await asyncio.wait_for(feedback._wait_cycle(), timeout=1)

    asyncio.run(scenario())
    assert not feedback._poll_now.is_set()


# -- indicator held by a graph node (bank.indicator) -------------------------------


def _lit(feedback, midi, notes):
    """Which of ``notes`` the last sent frames light in the indicator colour."""

    magenta = palette_index("magenta")
    encoder = feedback._encoders[ENC]
    on = encoder.state(True, magenta, "dark", magenta)
    sent = _sent(midi)
    return {note for note in notes if encoder.frame(1, note, on) in sent}


COLUMN_2 = (66, 76, 81)
COLUMN_3 = (67, 77, 82)


def test_held_indicator_has_no_end(make_config):
    feedback, banks, midi, clock = _setup(make_config)
    feedback._queue_dark()
    drain(feedback, clock)
    banks.set(ENC, 2)
    drain(feedback, clock)
    feedback.hold_bank_indicator("graph:g.n", ENC, True)
    clock.now += 60.0
    feedback._expire_overlays()
    assert feedback._overlays[ENC].until is None


def test_held_indicator_moves_with_the_bank(make_config):
    feedback, banks, midi, clock = _setup(make_config)
    feedback._queue_dark()
    drain(feedback, clock)
    feedback.hold_bank_indicator("graph:g.n", ENC, True)
    drain(feedback, clock)
    midi.sent.clear()

    banks.set(ENC, 3)
    drain(feedback, clock)
    assert _lit(feedback, midi, COLUMN_3) == set(COLUMN_3)
    assert feedback._overlays[ENC].until is None
    clock.now += 10.0
    feedback._expire_overlays()
    assert ENC in feedback._overlays


def test_held_indicator_follows_software_banks_on_the_shown_channel(make_config):
    """Desk: Nipple held, shown bank stays 1, the graph selects bank 2 then 3.

    The column of the active bank lights in the indicator colour on the channel
    of the shown bank, moves with the next bank, and the executor colours return
    when the modifier is released. ``bank_indicator_ms`` stays armed (800) but
    must not time the hold out.
    """

    def extra(data):
        data["feedback"]["enabled"] = True
        data["feedback"]["bank_indicator_ms"] = 800

    feedback, banks, midi, clock = _setup(make_config, extra)
    feedback._queue_dark()
    drain(feedback, clock)
    assert (banks.active(ENC), banks.shown(ENC)) == (1, 1)
    encoder = feedback._encoders[ENC]
    running = encoder.state(True, palette_index("red"), "dark", 0)
    midi.sent.clear()

    feedback.hold_bank_indicator("graph:standard_banks.bank_indicator1", ENC, True)
    assert banks.set(ENC, 2)
    drain(feedback, clock)
    assert banks.shown(ENC) == 1
    assert _lit(feedback, midi, COLUMN_2) == set(COLUMN_2)
    assert encoder.frame(1, 65, encoder.off()) in _sent(midi)
    assert feedback._overlays[ENC].until is None
    midi.sent.clear()

    assert banks.set(ENC, 3)
    drain(feedback, clock)
    assert banks.shown(ENC) == 1
    assert _lit(feedback, midi, COLUMN_3) == set(COLUMN_3)
    assert _lit(feedback, midi, COLUMN_2) == set()
    assert feedback._overlays[ENC].until is None

    keys = feedback._overlays[ENC].keys
    assert {channel for channel, _note in keys} == {1}
    for channel, note in keys:
        feedback._set_led(ENC, channel, note, running)
    midi.sent.clear()
    feedback.hold_bank_indicator("graph:standard_banks.bank_indicator1", ENC, False)
    drain(feedback, clock)
    assert ENC not in feedback._overlays
    assert {encoder.frame(1, note, running) for _channel, note in keys} <= set(_sent(midi))
    clock.now += 10.0
    feedback._expire_overlays()
    assert ENC not in feedback._overlays


def test_holding_turns_a_running_flash_into_a_held_indicator(make_config):
    feedback, banks, midi, clock = _setup(make_config)
    feedback._queue_dark()
    drain(feedback, clock)
    banks.set(ENC, 2)
    assert feedback._overlays[ENC].until is not None
    feedback.hold_bank_indicator("graph:g.n", ENC, True)
    assert feedback._overlays[ENC].until is None


def test_letting_go_returns_to_the_executor_state(make_config):
    feedback, banks, midi, clock = _setup(make_config)
    feedback._queue_dark()
    drain(feedback, clock)
    banks.set(ENC, 2)
    feedback.hold_bank_indicator("graph:g.n", ENC, True)
    drain(feedback, clock)
    assert _lit(feedback, midi, COLUMN_2) == set(COLUMN_2)
    midi.sent.clear()

    feedback.hold_bank_indicator("graph:g.n", ENC, False)
    drain(feedback, clock)
    assert ENC not in feedback._overlays
    # every key of the column is dark again; nothing stays lit in the indicator colour
    encoder = feedback._encoders[ENC]
    assert {encoder.frame(1, note, encoder.off()) for note in COLUMN_2} <= set(_sent(midi))


def test_without_a_holder_a_switch_is_the_timed_flash(make_config):
    feedback, banks, midi, clock = _setup(make_config)
    banks.set(ENC, 2)
    assert feedback._overlays[ENC].until == pytest.approx(clock.now + 2.0)


def test_indicator_off_means_no_held_indicator_either(make_config):
    def extra(data):
        data["feedback"]["bank_indicator_ms"] = 0

    feedback, banks, midi, clock = _setup(make_config, extra)
    feedback.hold_bank_indicator("graph:g.n", ENC, True)
    banks.set(ENC, 2)
    assert not feedback._overlays


def test_two_holders_keep_the_indicator_until_the_last_lets_go(make_config):
    feedback, banks, midi, clock = _setup(make_config)
    banks.set(ENC, 2)
    feedback.hold_bank_indicator("graph:a.n", ENC, True)
    feedback.hold_bank_indicator("graph:b.n", ENC, True)
    feedback.hold_bank_indicator("graph:a.n", ENC, False)
    assert feedback._overlays[ENC].until is None
    feedback.hold_bank_indicator("graph:b.n", ENC, False)
    assert ENC not in feedback._overlays


def test_releasing_a_graph_prefix_lets_its_holders_go(make_config):
    feedback, banks, midi, clock = _setup(make_config)
    banks.set(ENC, 2)
    feedback.hold_bank_indicator("graph:a.n", ENC, True)
    feedback.hold_bank_indicator("graph:b.n", ENC, True)
    feedback.release_bank_indicators("graph:a.")
    assert feedback._overlays[ENC].until is None
    feedback.release_bank_indicators("graph:b.")
    assert ENC not in feedback._overlays
    assert not feedback._holds


def test_dark_leds_leave_the_leds_a_graph_shows_alone(make_config):
    """A graph LED on a key without executor must not be switched off every cycle."""

    feedback, _banks, midi, clock = _setup(
        make_config, lambda data: data["mapping"].update(playbacks={})
    )
    dark = [led for led in feedback._dark if led.channel == 1]
    assert len(dark) >= 2, "without playbacks every LED key is dark"
    mine, other = dark[0], dark[1]
    feedback.set_graph_led(ENC, mine.note, palette_index("red"), 127)
    for _ in range(3):  # several poll cycles
        feedback._queue_dark()
        drain(feedback, clock)
    encoder = feedback._encoders[ENC]
    red = encoder.frame(1, mine.note, feedback._graph_state(ENC, palette_index("red"), 127))
    off = encoder.frame(1, mine.note, encoder.off())
    assert red in _sent(midi)
    assert _sent(midi).count(off) == 0
    # the other dark LED is still switched off as before
    assert encoder.frame(1, other.note, encoder.off()) in _sent(midi)
