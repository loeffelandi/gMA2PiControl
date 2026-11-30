"""OSC output: one MSC datagram becomes OSC at every target."""

from __future__ import annotations

import asyncio
import socket

import pytest

from ma2pi.activity import ActivityTracker
from ma2pi.osc.msc import build_packet, fire_packet, go_packet
from ma2pi.osc.output import OscOutput, send_osc
from ma2pi.osc.parse import parse_packet
from ma2pi.osc.receiver import SOURCE, OscReceiver, _udp_sendto


class _Client:
    def command(self, text: str) -> None:
        return None


def _config(make_config, **out):
    def mutate(data):
        data["osc"] = {
            "enabled": False,
            "port": 8000,
            "out": {
                "enabled": True,
                "port": 6005,
                "protocols": ["qlab"],
                "targets": [{"host": "127.0.0.1", "port": 53000}],
                **out,
            },
        }

    return make_config(mutate)


def _output(config, *, dry_run=False):
    sent: list[tuple[bytes, str, int]] = []
    activity = ActivityTracker()

    def on_activity(address: str, detail: str) -> None:
        activity.record_rx(SOURCE, "osc", f"{address} · {detail}")

    output = OscOutput(
        config,
        dry_run=dry_run,
        on_activity=on_activity,
        sendto=lambda packet, host, port: sent.append((packet, host, port)),
    )
    return output, sent, activity


def _summaries(activity: ActivityTracker) -> list[str]:
    return [entry["summary"] for entry in activity.snapshot()["log"]]


def test_same_datagram_reaches_every_target(make_config):
    config = _config(
        make_config,
        targets=[
            {"host": "10.0.0.1", "port": 53000},
            {"host": "10.0.0.2", "port": 53001},
        ],
    )
    output, sent, activity = _output(config)
    output.handle_datagram(go_packet(12))
    assert [item[1:] for item in sent] == [("10.0.0.1", 53000), ("10.0.0.2", 53001)]
    assert sent[0][0] == sent[1][0]
    assert _summaries(activity) == [
        "/cue/12/start · → 10.0.0.1:53000",
        "/cue/12/start · → 10.0.0.2:53001",
    ]
    assert activity.snapshot()["log"][0]["kind"] == "osc"


def test_one_failed_target_does_not_stop_the_other(make_config):
    config = _config(
        make_config,
        targets=[{"host": "dead", "port": 1}, {"host": "10.0.0.2", "port": 53000}],
    )
    output, sent, _activity = _output(config)

    def sendto(packet: bytes, host: str, port: int) -> None:
        if host == "dead":
            raise OSError("unreachable")
        sent.append((packet, host, port))

    output._sendto = sendto
    output.handle_datagram(go_packet(12))
    assert [item[1] for item in sent] == ["10.0.0.2"]


def test_empty_target_list_sends_nothing(make_config):
    output, sent, activity = _output(_config(make_config, targets=[]))
    output.handle_datagram(go_packet(12))
    assert sent == []
    assert _summaries(activity) == []


def test_device_and_group_are_translated(make_config):
    output, sent, _activity = _output(_config(make_config, device=5, group=2))
    output.handle_datagram(go_packet(12))
    output.handle_datagram(go_packet(12, device=5))
    output.handle_datagram(go_packet(12, device=0x71))
    assert len(sent) == 3


def test_foreign_device_is_dropped(make_config):
    output, sent, activity = _output(_config(make_config))
    output.handle_datagram(go_packet(12, device=5))
    assert sent == []
    assert _summaries(activity) == []


def test_damaged_and_fire_datagrams_are_dropped(make_config):
    output, sent, _activity = _output(_config(make_config))
    output.handle_datagram(b"hello")
    output.handle_datagram(fire_packet(1))
    assert sent == []


def test_set_sends_fader_float(make_config):
    output, sent, activity = _output(_config(make_config, protocols=[]))
    output.handle_datagram(build_packet("set", data=bytes((0x02, 0x02, 0x4C, 0x39))))
    assert len(sent) == 1
    message = parse_packet(sent[0][0])[0]
    assert message.address == "/exec/3.2/fader"
    assert message.args == (pytest.approx(0.45, abs=0.001),)
    assert _summaries(activity) == ["/exec/3.2/fader 0.450 · → 127.0.0.1:53000"]


def test_set_config_drops_a_device_it_used_to_accept(make_config):
    output, sent, _activity = _output(_config(make_config, device=5))
    output.handle_datagram(go_packet(12, device=5))
    output.set_config(_config(make_config, device=6))
    output.handle_datagram(go_packet(12, device=5))
    assert len(sent) == 1


def test_next_packet_uses_the_new_target_list(make_config):
    first = _config(make_config, targets=[{"host": "10.0.0.1", "port": 1}])
    second = _config(make_config, targets=[{"host": "10.0.0.2", "port": 2}])
    output, sent, _activity = _output(first)
    output.handle_datagram(go_packet(12))
    output.set_config(second)
    output.handle_datagram(go_packet(12))
    assert [item[1] for item in sent] == ["10.0.0.1", "10.0.0.2"]


def test_dry_run_logs_the_address_and_sends_nothing(make_config, caplog):
    output, sent, _activity = _output(_config(make_config), dry_run=True)
    with caplog.at_level("INFO"):
        output.handle_datagram(go_packet(12))
    assert sent == []
    assert any("dry-run: OSC /cue/12/start" in record.message for record in caplog.records)


def test_broadcast_is_allowed_only_for_osc_out(monkeypatch):
    seen: dict[str, object] = {}

    class _Sock:
        def setsockopt(self, _level, opt, value):
            if opt == socket.SO_BROADCAST:
                seen["broadcast"] = value

        def sendto(self, _packet, addr):
            seen["addr"] = addr

        def close(self):
            return None

    monkeypatch.setattr("ma2pi.osc.output.socket.socket", lambda *_args, **_kwargs: _Sock())
    send_osc(b"osc", "255.255.255.255", 53000)
    assert seen == {"broadcast": 1, "addr": ("255.255.255.255", 53000)}
    with pytest.raises(OSError, match="Broadcast"):
        _udp_sendto(b"msc", "255.255.255.255", 6004)


def test_enable_while_running_leaves_the_receiver_off(make_config):
    port = _free_msc_port()
    disabled = _config(make_config, enabled=False, port=port)
    enabled = _config(
        make_config,
        enabled=True,
        port=port,
        targets=[{"host": "127.0.0.1", "port": 9}],
    )
    sent: list[tuple[bytes, str, int]] = []
    activity = ActivityTracker()
    output = OscOutput(
        disabled,
        on_activity=lambda address, detail: activity.record_rx(
            SOURCE, "osc", f"{address} · {detail}"
        ),
        sendto=lambda packet, host, dest: sent.append((packet, host, dest)),
    )
    receiver = OscReceiver(disabled, _Client(), sendto=lambda *_args: None)

    async def scenario():
        out_task = asyncio.create_task(output.run())
        in_task = asyncio.create_task(receiver.run())
        try:
            await asyncio.sleep(0.05)
            assert not output.listening
            assert not receiver.listening
            output.set_config(enabled)
            receiver.set_config(enabled)
            for _ in range(50):
                if output.listening:
                    break
                await asyncio.sleep(0.02)
            assert output.listening
            assert not receiver.listening
            _poke(port, go_packet(12))
            for _ in range(50):
                if sent:
                    break
                await asyncio.sleep(0.02)
            assert sent
            assert "/cue/12/start" in _summaries(activity)[0]
            assert "127.0.0.1:9" in _summaries(activity)[0]
        finally:
            out_task.cancel()
            in_task.cancel()
            await asyncio.gather(out_task, in_task, return_exceptions=True)

    asyncio.run(scenario())


def test_port_change_rebinds(make_config):
    first = _free_msc_port()
    second = _free_msc_port(avoid={first})
    output, sent, _activity = _output(_config(make_config, port=first))

    async def scenario():
        task = asyncio.create_task(output.run())
        try:
            await _until(lambda: output.listening)
            output.set_config(_config(make_config, port=second))
            await _until(lambda: output._bind_key == second)
            _poke(first, go_packet(12))
            await asyncio.sleep(0.05)
            assert sent == []
            _poke(second, go_packet(12))
            await _until(lambda: len(sent) == 1)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    asyncio.run(scenario())


def _free_msc_port(*, avoid: set[int] | None = None) -> int:
    skipped = avoid or set()
    for port in range(6090, 6101):
        if port in skipped:
            continue
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind(("0.0.0.0", port))
        except OSError:
            sock.close()
            continue
        sock.close()
        return port
    raise RuntimeError("kein MSC-Port frei")


def _poke(port: int, packet: bytes) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.sendto(packet, ("127.0.0.1", port))
    finally:
        sock.close()


async def _until(ready) -> None:
    for _ in range(50):
        if ready():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("Zeit abgelaufen")
