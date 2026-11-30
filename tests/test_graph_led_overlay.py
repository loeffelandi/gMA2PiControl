"""A graph LED covers an executor-feedback note until the graph releases it."""

from __future__ import annotations

from ma2pi.banks import BankState
from ma2pi.feedback import ExecutorFeedback
from ma2pi.feedback.encoders import palette_index
from ma2pi.feedback.snapshot import parse_playbacks
from ma2pi.feedback.targets import RequestBlock, response_page

from .test_feedback import FakeClient, FakeClock, FakeMidi, drain, playbacks_payload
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


def _sent(midi, note):
    return [
        data
        for device, data in midi.sent
        if device == ENC and len(data) > 1 and data[1] == note
    ]


def _apply_color(feedback, target, color):
    snapshot = parse_playbacks(
        playbacks_payload(
            response_page(target.page),
            2,
            [{"iExec": target.executor - 1, "isRun": True, "bC": color}],
        )
    )
    assert snapshot is not None
    feedback._apply(snapshot, RequestBlock(target.page, 0, max(target.executor, 1), 2, 2))


def test_graph_led_holds_executor_note_until_release(make_config):
    feedback, _banks, midi, clock = _setup(make_config)
    target = next(item for item in feedback.targets if item.device == ENC and item.channel == 1)
    encoder = feedback._encoders[ENC]
    fallback = palette_index(feedback.config.feedback.fallback_color)
    off_state = feedback.config.feedback.off_state
    green = encoder.state(True, palette_index("green"), off_state, fallback)
    graph = feedback._graph_state(ENC, palette_index("blue"), 127)
    assert graph is not None and graph != green

    _apply_color(feedback, target, "#ff0000")
    drain(feedback, clock)
    midi.sent.clear()

    feedback.set_graph_led(ENC, target.note, palette_index("blue"), 127)
    drain(feedback, clock)
    assert encoder.frame(1, target.note, graph) in _sent(midi, target.note)
    midi.sent.clear()

    for _ in range(3):
        _apply_color(feedback, target, "#00ff00")
        feedback._queue_dark()
        drain(feedback, clock)
    assert (ENC, target.note) in feedback._graph_leds
    assert feedback._desired[(ENC, target.note)] == green
    assert encoder.frame(1, target.note, green) not in _sent(midi, target.note)

    midi.sent.clear()
    feedback.set_graph_led(ENC, target.note, palette_index("blue"), 0)
    drain(feedback, clock)
    assert (ENC, target.note) not in feedback._graph_leds
    assert encoder.frame(1, target.note, green) in _sent(midi, target.note)
