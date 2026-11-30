"""The embedded web UI as a daemon service: start, status broadcast, teardown."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from typing import Any, Callable

from .activity import ActivityTracker
from .config import AppConfig
from .config_store import config_paths
from .device_learn import DeviceLearnManager
from .hid_input import HidManager
from .learn import LearnManager
from .ma2_client import Ma2Client
from .midi_input import MidiManager
from .midi_remote_service import MidiRemoteService
from .network import NetworkManagerBackend, NetworkService, PendingStore
from .power import PowerService
from .recovery import (
    MONITOR_INTERVAL as RECOVERY_MONITOR_INTERVAL,
    RecoveryBackend,
    RecoveryService,
    RecoveryStore,
)
from .runtime import ConfigStore
from .graph.watch import PUMP_INTERVAL, GraphWatch
from .snapshots import activity_event, bank_event, device_presence, status_snapshot

LOGGER = logging.getLogger("ma2pi")


@dataclass(slots=True)
class WebService:
    """What ``start_web`` brought up and ``stop`` has to take down again."""

    runner: Any
    broadcast_task: "asyncio.Task[None]"
    bus: Any
    network: NetworkService
    recovery_task: "asyncio.Task[None]"
    watch_task: "asyncio.Task[None] | None" = None

    async def stop(self) -> None:
        if self.watch_task is not None:
            self.watch_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self.watch_task
        self.recovery_task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await self.recovery_task
        await self.network.close()
        self.broadcast_task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await self.broadcast_task
        self.bus.close_all()
        with contextlib.suppress(Exception):
            await self.runner.cleanup()


def _build_network_services(config: AppConfig) -> tuple[NetworkService, RecoveryService]:
    paths = config_paths(config)
    network = NetworkService(
        NetworkManagerBackend(),
        PendingStore(paths.state_dir / "network-pending.json"),
        port=config.web.port,
    )
    recovery = RecoveryService(
        RecoveryBackend(),
        RecoveryStore(paths.state_dir / "recovery.json"),
        port=config.web.port,
    )
    return network, recovery


async def _resume(network: NetworkService, recovery: RecoveryService) -> None:
    try:
        await network.resume()
    except Exception as exc:  # a broken pending file must not stop the daemon
        LOGGER.error("Netzwerk-Pending-Zustand konnte nicht geladen werden: %s", exc)
    try:
        await recovery.resume()
    except Exception as exc:
        LOGGER.error("Rettungs-WLAN konnte nicht geladen werden: %s", exc)


MODE_KEYS = ("screen_mode", "screen_modifier_held", "screen_encoder_active")


async def _broadcast(
    bus: Any,
    activity: ActivityTracker | None,
    status: Callable[[], dict],
    presence: Any,
) -> None:
    """Push status once per second (at once when the encoder mode changes) and activity deltas every 250 ms."""
    tick = 0
    last_mode: tuple | None = None
    while True:
        await asyncio.sleep(0.25)
        presence.publish(bus)
        event = activity_event(activity) if activity is not None else None
        if event is not None and bus.subscriber_count:
            bus.publish(event)
        tick += 1
        if not bus.subscriber_count:
            continue
        snapshot = status()
        mode = tuple(snapshot.get(key) for key in MODE_KEYS)
        if tick % 4 == 0 or mode != last_mode:
            bus.publish({"type": "status", "data": snapshot})
        last_mode = mode


async def start_web(
    config: AppConfig,
    client: Ma2Client,
    store: ConfigStore,
    learn: LearnManager,
    device_learn: DeviceLearnManager | None = None,
    activity: ActivityTracker | None = None,
    hid: HidManager | None = None,
    midi: MidiManager | None = None,
    midi_remote: MidiRemoteService | None = None,
    power: PowerService | None = None,
    graph=None,
    banks=None,
) -> WebService | None:
    """Start the embedded UI; ``None`` when the port cannot be bound."""
    from aiohttp import web as aiohttp_web

    from .web import BUS_KEY, PRESENCE_KEY, create_app

    seen_devices: set[str] = set()

    def presence() -> dict[str, dict]:
        if hid is None or midi is None:
            return {}
        return device_presence(store.config, seen_devices, hid, midi)

    def status() -> dict:
        return status_snapshot(
            client, store, activity, presence(), midi_remote, power, graph, banks
        )

    watch = GraphWatch(graph) if graph is not None else None
    network, recovery = _build_network_services(config)
    app = create_app(
        config,
        status_provider=status,
        config_store=store,
        learn_manager=learn,
        device_learn_manager=device_learn,
        network_service=network,
        recovery_service=recovery,
        power_service=power,
        midi_remote_service=midi_remote,
        graph_watch=watch,
    )
    runner = aiohttp_web.AppRunner(app, access_log=None)
    await runner.setup()
    site = aiohttp_web.TCPSite(runner, config.web.bind, config.web.port)
    try:
        await site.start()
    except OSError as exc:
        LOGGER.error(
            "Web-UI konnte %s:%s nicht binden: %s", config.web.bind, config.web.port, exc
        )
        await runner.cleanup()
        return None

    bus = app[BUS_KEY]
    wiring_presence = app[PRESENCE_KEY]
    network.publish = bus.publish
    recovery.publish = bus.publish
    if banks is not None:
        banks.add_listener(lambda change: bus.publish(bank_event(change)))
    await _resume(network, recovery)
    task = asyncio.create_task(
        _broadcast(bus, activity, status, wiring_presence), name="ma2pi-web-status"
    )
    recovery_task = asyncio.create_task(
        recovery_loop(network, recovery), name="ma2pi-recovery"
    )
    LOGGER.info("Web-UI erreichbar unter http://%s:%s/", config.web.bind, config.web.port)
    watch_task = (
        asyncio.create_task(graph_watch_loop(watch), name="ma2pi-graph-watch")
        if watch is not None
        else None
    )
    return WebService(runner, task, bus, network, recovery_task, watch_task)


async def graph_watch_loop(watch: GraphWatch) -> None:
    """Publish the values of watched graphs, at most ten times a second."""

    while True:
        await asyncio.sleep(PUMP_INTERVAL)
        try:
            watch.pump()
        except Exception as exc:  # pragma: no cover - defensive
            LOGGER.error("Graph-Anzeige fehlgeschlagen: %s", exc)


async def recovery_loop(network: NetworkService, recovery: RecoveryService) -> None:
    """Enable the recovery hotspot only after a sustained wired outage."""
    while True:
        await asyncio.sleep(RECOVERY_MONITOR_INTERVAL)
        try:
            await recovery.auto_cycle(await network.wired_ok())
        except Exception as exc:  # pragma: no cover - defensive
            LOGGER.error("Rettungs-WLAN-Prüfung fehlgeschlagen: %s", exc)
