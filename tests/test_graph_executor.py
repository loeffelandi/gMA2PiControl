"""``input.executor``: executor states from the poller reach the graph, independent of LED feedback."""

from __future__ import annotations

from ma2pi.feedback import ExecutorFeedback

from .graph_helpers import graph_config, make_graph, runtime_for
from .test_graph_nodes import ASL, ctrl
from .test_poller import FakeClient, answer_from, payload


class Midi:
    open_devices: dict = {}
    open_generations: dict = {}

    def send(self, device, payload) -> bool:
        return True


def _graph(make_config, feedback_enabled: bool):
    def mutate(data):
        data["feedback"]["enabled"] = feedback_enabled

    nodes = {
        "x": {"type": "input.executor", "page": 2, "executor": 7},
        "l": {"type": "debug.log", "label": "run"},
    }
    config = graph_config(make_config, {"g": make_graph(nodes, {"l.in": "x.running"})}, mutate=mutate)
    runtime, _ = runtime_for(config)
    return config, runtime


def _wire(config, runtime, client):
    feedback = ExecutorFeedback(config, client, Midi(), timeout=0.05)
    feedback.set_graph_listener(runtime.executor_update)
    feedback.set_graph_targets(runtime.executor_targets())
    return feedback


def _running(runtime):
    return runtime.graphs["g"].by_id["x"].out


async def test_executor_state_reaches_the_graph_with_feedback_off(make_config):
    config, runtime = _graph(make_config, feedback_enabled=False)
    assert runtime.executor_targets() == {(2, 7)}

    def answer(page, start, count, items_type):
        data = payload(2, items_type, range(start + 1, start + count + 1))
        data["itemGroups"][0]["items"][0][1]["isRun"] = True
        return data

    client = FakeClient(answer)
    feedback = _wire(config, runtime, client)
    assert _running(runtime)["valid"] is False  # nothing known before the first answer
    await feedback.step()
    assert client.requests and client.requests[0][0] == 2
    assert _running(runtime)["running"] is True and _running(runtime)["valid"] is True


async def test_connection_loss_makes_the_graph_input_invalid(make_config):
    config, runtime = _graph(make_config, feedback_enabled=True)
    client = FakeClient(answer_from({}))
    feedback = _wire(config, runtime, client)
    await feedback.step()
    assert _running(runtime)["valid"] is True
    feedback.reset()
    assert _running(runtime)["valid"] is False and _running(runtime)["running"] is False


def test_no_graph_target_means_no_graph_request(make_config):
    config = graph_config(make_config, {"g": make_graph({"n": {"type": "meta.note", "text": "x"}}, {})})
    runtime, _ = runtime_for(config)
    assert runtime.executor_targets() == set()
    _ = ctrl, ASL


def test_executor_state_drives_a_led_and_a_press_closes_the_loop(make_config):
    from .graph_helpers import key
    from .test_graph_nodes import build, ctrl

    runtime, sinks = build(
        make_config,
        {
            "x": {"type": "input.executor", "page": 1, "executor": 5},
            "l": {"type": "led.set", "device": "asl-mk2-e4b3", "note": 40, "color_on": 3, "level_on": 100},
            "k": ctrl(),
            "b": {"type": "playback.button", "executor": 5, "button": 1, "transport": "web"},
        },
        {"l.on": "x.running", "b.in": "k.held"},
    )
    sinks.take()
    runtime.executor_update(1, 5, running=True, fader=0.0, color=0.0, valid=True)
    assert [c[0] for c in sinks.take()] == ["led"]
    runtime.on_event(key("fix", 1), 0.0)
    runtime.on_event(key("fix", 0), 0.0)
    assert [c[0] for c in sinks.take()] == ["playback_button", "playback_button"]
    runtime.executor_update(1, 5, running=False, fader=0.0, color=0.0, valid=True)
    assert sinks.take()[0][-2:] == (0, 0)
