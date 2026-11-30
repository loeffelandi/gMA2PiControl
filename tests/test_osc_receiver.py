"""OSC receiver dispatch: MSC unicast, command gate, dry-run, activity."""

from __future__ import annotations

import asyncio
import ipaddress
import socket

import pytest

from ma2pi.activity import ActivityTracker
from ma2pi.osc.parse import encode_message
from ma2pi.osc.receiver import (
    SOURCE,
    OscReceiver,
    _udp_sendto,
    is_broadcast_host,
    local_broadcast_addresses,
)
from ma2pi.osc.msc import go_packet, stop_packet


class _Client:
    def __init__(self) -> None:
        self.commands: list[str] = []

    def command(self, text: str) -> None:
        self.commands.append(text)


def _receiver(
    make_config, *, dry_run=False, allow_commands=False, routes=(), host=None, msc_enabled=True
):
    def mutate(data):
        data["osc"] = {
            "enabled": True,
            "allow_commands": allow_commands,
            "msc": {
                "enabled": msc_enabled,
                "port": 6004,
                **({"host": host} if host else {}),
            },
            "routes": [dict(r) for r in routes],
        }

    config = make_config(mutate)
    sent: list[tuple[bytes, str, int]] = []
    activity = ActivityTracker()

    def on_activity(address: str, detail: str) -> None:
        activity.record_rx(SOURCE, "osc", f"{address} · {detail}")

    receiver = OscReceiver(
        config,
        _Client(),
        dry_run=dry_run,
        on_activity=on_activity,
        sendto=lambda packet, h, p: sent.append((packet, h, p)),
    )
    return receiver, sent, activity


def test_qlab_protocol_uses_the_cue_from_the_message(make_config):
    def mutate(data):
        data["osc"] = {
            "enabled": True,
            "msc": {
                "enabled": True,
                "port": 6004,
                "page": "1",
                "exec": "5",
                "protocols": ["qlab"],
            },
            "routes": [],
        }

    config = make_config(mutate)
    sent: list[tuple[bytes, str, int]] = []
    receiver = OscReceiver(
        config,
        _Client(),
        sendto=lambda packet, host, port: sent.append((packet, host, port)),
    )
    receiver.handle_datagram(encode_message("/cue/35/start"))
    receiver.handle_datagram(encode_message("/workspace/1/cue/2/pause"))
    assert sent[0][0] == go_packet("35")
    assert sent[1][0] == stop_packet()


def test_exec_page_mode_reads_the_target_from_the_address(make_config):
    def mutate(data):
        data["osc"] = {
            "enabled": True,
            "msc": {
                "enabled": True,
                "port": 6004,
                "mode": "exec_page",
                "protocols": ["qlab"],
            },
            "routes": [],
        }

    config = make_config(mutate)
    sent: list[tuple[bytes, str, int]] = []
    receiver = OscReceiver(
        config,
        _Client(),
        sendto=lambda packet, host, port: sent.append((packet, host, port)),
    )
    receiver.handle_datagram(encode_message("/exec/5.1/cue/35/start"))
    receiver.handle_datagram(encode_message("/cue/35/start"))
    receiver.handle_datagram(encode_message("/exec/5/cue/35/start"))
    assert sent == [(go_packet("35", exec=5, page=1), config.ma2.host, 6004)]


def test_set_config_uses_the_new_device_without_binding(make_config):
    routes = [
        {
            "match": "/cue/{cue}/start",
            "via": "msc",
            "command": "go",
            "cue": "{cue}",
            "page": "1",
            "exec": "5",
        }
    ]
    receiver, sent, _activity = _receiver(make_config, routes=routes)
    receiver.handle_datagram(encode_message("/cue/35/start"))
    addressed = make_config(
        lambda data: data.__setitem__(
            "osc",
            {
                "enabled": True,
                "msc": {"enabled": True, "port": 6004, "send": "device", "device": 5},
                "routes": [dict(row) for row in routes],
            },
        )
    )
    receiver.set_config(addressed)
    receiver.handle_datagram(encode_message("/cue/35/start"))
    assert sent[0][0][14] == 0x7F
    assert sent[1][0][14] == 0x05
    assert receiver._transport is None
    assert receiver._bind_key is None


def test_msc_switch_off_keeps_command_routes(make_config):
    routes = [
        {"match": "/cue/{cue}/start", "via": "msc", "command": "go", "cue": "{cue}"},
        {"match": "/cmd", "via": "command", "text": "$1"},
    ]
    receiver, sent, _ = _receiver(
        make_config, routes=routes, allow_commands=True, msc_enabled=False
    )
    receiver.handle_datagram(encode_message("/cue/35/start"))
    receiver.handle_datagram(encode_message("/cmd", "Go Executor 1.5"))
    assert sent == []
    assert receiver._client.commands == ["Go Executor 1.5"]


def test_msc_unicast_uses_ma2_host(make_config):
    routes = [
        {
            "match": "/cue/{cue}/start",
            "via": "msc",
            "command": "go",
            "cue": "{cue}",
            "page": "1",
            "exec": "5",
        }
    ]
    receiver, sent, activity = _receiver(make_config, routes=routes)
    receiver.handle_datagram(encode_message("/cue/35/start"))
    assert len(sent) == 1
    packet, host, port = sent[0]
    assert host == receiver._config.ma2.host
    assert port == 6004
    assert packet == go_packet("35", exec=5, page=1)
    assert host != "255.255.255.255"
    entries = [e for e in activity.snapshot()["log"] if e["device"] == SOURCE]
    assert entries
    assert "msc go" in entries[-1]["summary"]


def test_command_blocked_without_allow(make_config):
    routes = [{"match": "/cmd", "via": "command", "text": "$1"}]
    receiver, sent, _ = _receiver(make_config, routes=routes, allow_commands=False)
    receiver.handle_datagram(encode_message("/cmd", "Go Executor 1.5"))
    assert sent == []
    assert receiver._client.commands == []


def test_command_sent_with_allow(make_config):
    routes = [{"match": "/cmd", "via": "command", "text": "$1"}]
    receiver, sent, _ = _receiver(make_config, routes=routes, allow_commands=True)
    receiver.handle_datagram(encode_message("/cmd", "Go Executor 1.5"))
    assert receiver._client.commands == ["Go Executor 1.5"]
    assert sent == []


def test_msc_without_allow_commands_still_sends(make_config):
    routes = [
        {
            "match": "/cue/{cue}/go",
            "via": "msc",
            "command": "go",
            "cue": "{cue}",
            "page": "1",
            "exec": "1",
        }
    ]
    receiver, sent, _ = _receiver(make_config, routes=routes, allow_commands=False)
    receiver.handle_datagram(encode_message("/cue/1/go"))
    assert len(sent) == 1


def test_dry_run_logs_without_sending(make_config, caplog):
    routes = [
        {
            "match": "/cue/{cue}/go",
            "via": "msc",
            "command": "go",
            "cue": "{cue}",
            "page": "1",
            "exec": "1",
        },
        {"match": "/cmd", "via": "command", "text": "$1"},
    ]
    receiver, sent, _ = _receiver(
        make_config, routes=routes, allow_commands=True, dry_run=True
    )
    with caplog.at_level("INFO"):
        receiver.handle_datagram(encode_message("/cue/2/go"))
        receiver.handle_datagram(encode_message("/cmd", "Page 1"))
    assert sent == []
    assert receiver._client.commands == []
    assert any("dry-run: OSC MSC" in r.message for r in caplog.records)
    assert any("dry-run: OSC command" in r.message for r in caplog.records)


def _osc_config(make_config, **osc):
    def mutate(data):
        data["osc"] = {
            "enabled": False,
            "bind": "127.0.0.1",
            "port": 8000,
            "routes": [],
            **osc,
        }

    return make_config(mutate)


def _free_udp_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def _stop(task: asyncio.Task[None]):
    task.cancel()
    return asyncio.gather(task, return_exceptions=True)


def test_non_ascii_cue_is_dropped(make_config, caplog):
    routes = [
        {
            "match": "/go",
            "via": "msc",
            "command": "go",
            "cue": "Bühne",
            "page": "1",
            "exec": "1",
        }
    ]
    receiver, sent, _ = _receiver(make_config, routes=routes)
    with caplog.at_level("WARNING"):
        receiver.handle_datagram(encode_message("/go"))
    assert sent == []
    assert any("OSC MSC" in record.message for record in caplog.records)


def test_dispatch_error_does_not_escape(make_config, monkeypatch, caplog):
    def boom(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("ma2pi.osc.receiver.packet_for", boom)
    routes = [
        {
            "match": "/go",
            "via": "msc",
            "command": "go",
            "cue": "1",
            "page": "1",
            "exec": "1",
        }
    ]
    receiver, sent, _ = _receiver(make_config, routes=routes)
    with caplog.at_level("WARNING"):
        receiver.handle_datagram(encode_message("/go"))
    assert sent == []
    assert any("verworfen" in record.message for record in caplog.records)


def test_config_saved_during_sync_still_binds(make_config):
    disabled = _osc_config(make_config, enabled=False)
    port = _free_udp_port()
    enabled = _osc_config(make_config, enabled=True, bind="127.0.0.1", port=port)
    receiver = OscReceiver(disabled, _Client(), sendto=lambda *_args: None)
    original = receiver._sync_socket
    armed = True

    async def wrapped():
        nonlocal armed
        failed = await original()
        if armed:
            armed = False
            # Lands after this pass decided to stay closed. The wake must survive.
            receiver.set_config(enabled)
        return failed

    receiver._sync_socket = wrapped  # type: ignore[method-assign]

    async def scenario():
        task = asyncio.create_task(receiver.run())
        try:
            for _ in range(50):
                if receiver.listening:
                    break
                await asyncio.sleep(0.02)
            assert receiver.listening
            assert receiver._bind_key == ("127.0.0.1", port)
        finally:
            await _stop(task)

    asyncio.run(scenario())


def test_failed_bind_retries_until_the_port_is_free(make_config, monkeypatch):
    monkeypatch.setattr("ma2pi.osc.receiver.BIND_RETRY_S", 0.05)
    port = _free_udp_port()
    config = _osc_config(make_config, enabled=True, bind="127.0.0.1", port=port)
    receiver = OscReceiver(config, _Client(), sendto=lambda *_args: None)
    attempts = 0
    real = asyncio.BaseEventLoop.create_datagram_endpoint

    async def flaky(self, protocol_factory, local_addr=None, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise OSError(98, "Address already in use")
        return await real(self, protocol_factory, local_addr=local_addr, **kwargs)

    monkeypatch.setattr(asyncio.BaseEventLoop, "create_datagram_endpoint", flaky)

    async def scenario():
        task = asyncio.create_task(receiver.run())
        try:
            for _ in range(40):
                if receiver.listening:
                    break
                await asyncio.sleep(0.05)
            assert receiver.listening
            assert attempts >= 2
        finally:
            await _stop(task)

    asyncio.run(scenario())


def test_stop_cancels_waiters(make_config, capsys):
    receiver = OscReceiver(
        _osc_config(make_config, enabled=False),
        _Client(),
        sendto=lambda *_args: None,
    )

    async def scenario():
        task = asyncio.create_task(receiver.run())
        await asyncio.sleep(0.05)
        await _stop(task)
        names = {item.get_name() for item in asyncio.all_tasks() if not item.done()}
        assert "ma2pi-osc-get" not in names
        assert "ma2pi-osc-wake" not in names

    asyncio.run(scenario())
    captured = capsys.readouterr()
    assert "Task was destroyed" not in captured.err
    assert "Task was destroyed" not in captured.out


def test_directed_broadcast_is_refused(monkeypatch):
    monkeypatch.setattr(
        "ma2pi.osc.receiver.local_broadcast_addresses",
        lambda: {"192.168.178.255"},
    )
    assert is_broadcast_host("192.168.178.255")
    assert is_broadcast_host("255.255.255.255")
    assert not is_broadcast_host("192.168.178.21")
    with pytest.raises(OSError, match="Broadcast"):
        _udp_sendto(b"\x00", "192.168.178.255", 6004)
    with pytest.raises(OSError, match="Broadcast"):
        _udp_sendto(b"\x00", "255.255.255.255", 6004)


def test_missing_interface_list_still_sends_unicast(monkeypatch):
    monkeypatch.setattr(
        "ma2pi.osc.receiver.socket.if_nameindex",
        lambda: (_ for _ in ()).throw(OSError(97, "Address family not supported")),
    )
    sent: dict[str, object] = {}

    class _Sock:
        def setsockopt(self, *_args):
            return None

        def sendto(self, packet, addr):
            sent["packet"] = packet
            sent["addr"] = addr

        def close(self):
            return None

    monkeypatch.setattr("ma2pi.osc.receiver.socket.socket", lambda *_args: _Sock())
    assert local_broadcast_addresses() == set()
    _udp_sendto(b"go", "192.168.178.72", 6004)
    assert sent == {"packet": b"go", "addr": ("192.168.178.72", 6004)}


def test_local_interface_broadcasts_are_refused():
    for host in local_broadcast_addresses():
        ipaddress.IPv4Address(host)
        with pytest.raises(OSError, match="Broadcast"):
            _udp_sendto(b"\x00", host, 9)
