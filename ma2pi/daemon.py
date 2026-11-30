"""The daemon: wire the services, run the background tasks, shut down in order.

``run_daemon`` is only the sequence; ``build_services`` creates and wires the
objects, ``start_tasks`` brings the connection and the background tasks up and
``shutdown`` takes everything down again.  The order in ``start_tasks`` and
``shutdown`` matters and is pinned by ``tests/test_daemon_order.py``.
"""

from __future__ import annotations

import asyncio
import logging
import signal
from collections.abc import Callable
from dataclasses import dataclass

from . import PRODUCT_NAME, __version__
from .activity import ActivityTracker, describe_midi, record_ma2_frame
from .config import AppConfig
from .config.bindings import FINE, NIPPLE, resolved_controls
from .config_store import config_paths
from .device_learn import DeviceLearnManager
from .events import DeviceLost, InputEvent
from .feedback import ExecutorFeedback
from .graph.runtime import GraphRuntime
from .graph.standard import SIGNAL_ACTIVE
from .banks import BankState
from .graph_bridge import GraphBridge
from .hid_input import HidManager
from .learn import LearnManager
from .led_service import led_loop, led_step, resolve_led_device_name
from .logging_setup import setup_logging
from .ma2_client import Ma2Client
from .mapping import MappingEngine
from .midi_input import MidiManager
from .midi_remote_service import MidiRemoteService
from .osc.output import OscOutput
from .osc.receiver import SOURCE as OSC_SOURCE
from .osc.receiver import OscReceiver
from .pipeline import device_learn_loop, learn_loop, process_input
from .playback import PlaybackRouter
from .power import PowerService
from .runtime import ConfigStore
from .topology import ExecutorTopology
from .web_service import WebService, start_web

LOGGER = logging.getLogger("ma2pi")


@dataclass(slots=True)
class Services:
    """Everything ``run_daemon`` creates, wired but not started."""

    config: AppConfig
    dry_run: bool
    queue: "asyncio.Queue[InputEvent | DeviceLost]"
    client: Ma2Client
    activity: ActivityTracker
    engine: MappingEngine
    store: ConfigStore
    learn: LearnManager
    device_learn: DeviceLearnManager
    topology: ExecutorTopology
    midi_remote: MidiRemoteService
    playback: PlaybackRouter
    hid: HidManager
    midi: MidiManager
    power: PowerService
    feedback: ExecutorFeedback
    led_holder: dict
    graph: GraphRuntime
    bridge: GraphBridge
    banks: BankState
    osc: OscReceiver
    osc_out: OscOutput
    web: WebService | None = None


@dataclass(slots=True)
class Tasks:
    """The background tasks of a running daemon."""

    led: "asyncio.Task[None]"
    encoder: "asyncio.Task[None]"
    hid: "asyncio.Task[None]"
    midi: "asyncio.Task[None]"
    input: "asyncio.Task[None]"
    learn: "asyncio.Task[None]"
    device_learn: "asyncio.Task[None]"
    feedback: "asyncio.Task[None]"
    osc: "asyncio.Task[None]"
    osc_out: "asyncio.Task[None]"

    def watched(self) -> tuple["asyncio.Task[None]", ...]:
        return (
            self.encoder,
            self.hid,
            self.midi,
            self.input,
            self.learn,
            self.device_learn,
            self.led,
            self.feedback,
            self.osc,
            self.osc_out,
        )


def _wire_learn(sv: Services) -> None:
    """Learn sessions release every held control before they take over input."""

    def release_for_learn(dev: str | None) -> None:
        send = sv.client.authenticated or sv.client.dry_run
        if dev is None:
            sv.playback.cleanup(send=send)
            sv.engine.cleanup(send=send)
        else:
            sv.playback.release_device(dev, send=send)
            sv.engine.release_device(dev, send=send)

    # Global Mapping-Learn intercepts events from every device in the input
    # pipeline, so starting it must release any held controls on all devices.
    sv.learn.on_start = lambda _dev: release_for_learn(None)
    sv.device_learn.on_start = release_for_learn


def _wire_connection(sv: Services) -> None:
    client = sv.client
    client.add_connection_lost_callback(sv.engine.on_connection_lost)
    client.add_connection_lost_callback(lambda: sv.graph.connection_lost())
    if hasattr(sv.playback, "on_connection_lost"):
        client.add_connection_lost_callback(sv.playback.on_connection_lost)
    client.add_connection_lost_callback(sv.feedback.reset)
    # The MIDI remotes are rolled out once per Web Remote connect (a restarted MA
    # or another show comes with a new session), never periodically.
    client.add_connection_established_callback(sv.midi_remote.request_sync)


def _register_activate_hooks(sv: Services) -> None:
    store = sv.store
    store.add_activate_hook(sv.midi_remote.set_config)
    store.add_activate_hook(sv.osc.set_config)
    store.add_activate_hook(sv.osc_out.set_config)
    store.add_activate_hook(sv.power.set_config)
    store.add_activate_hook(sv.hid.set_config)
    store.add_activate_hook(sv.midi.set_config)
    store.add_activate_hook(sv.feedback.set_config)
    store.add_activate_hook(lambda cfg: sv.feedback.set_graph_targets(sv.graph.executor_targets()))
    store.add_activate_hook(sv.learn.set_config)
    store.add_activate_hook(sv.device_learn.set_config)
    store.add_activate_hook(
        lambda cfg: logging.getLogger().setLevel(cfg.logging.level.upper())
    )
    store.add_activate_hook(
        lambda cfg: led_step(
            cfg, sv.client, sv.midi, sv.led_holder, _led_released(sv), sv.bridge.resend_leds
        )
    )


def _fixed_led_devices(config: AppConfig) -> set[str]:
    name = resolve_led_device_name(config) if config.led.enabled else None
    return {name} if name is not None else set()


def _led_released(sv: Services) -> Callable[[str], None]:
    """``[led]`` handed the buttons of a device back: feedback and graph show theirs again."""

    def released(name: str) -> None:
        sv.feedback.resend_device(name)
        if sv.led_holder.get("led") is None:  # not about to be reopened
            sv.bridge.resend_leds(name)

    return released


def build_services(config: AppConfig, dry_run: bool) -> Services:
    queue: asyncio.Queue[InputEvent | DeviceLost] = asyncio.Queue(maxsize=1000)
    client = Ma2Client(config, dry_run=dry_run)
    activity = ActivityTracker()
    client.on_frame = lambda kind, frame: record_ma2_frame(activity, kind, frame)
    engine = MappingEngine(config, client)
    store = ConfigStore(config, engine, config_paths(config), client=client)
    learn = LearnManager(config)
    device_learn = DeviceLearnManager(config)
    topology = ExecutorTopology()
    midi_remote = MidiRemoteService(config, dry_run=dry_run)

    def note_osc(address: str, detail: str) -> None:
        activity.record_rx(OSC_SOURCE, "osc", f"{address} · {detail}")

    osc = OscReceiver(config, client, dry_run=dry_run, on_activity=note_osc)
    osc_out = OscOutput(config, dry_run=dry_run, on_activity=note_osc)
    playback = PlaybackRouter(engine, client, topology=topology, midi=midi_remote)
    store.set_playback(playback)
    hid = HidManager(config)
    midi = MidiManager(config)
    power = PowerService(
        config.power,
        dry_run=dry_run,
        notify=lambda text: client.command(f'Echo "{text}"'),
        record=lambda text: activity.record_rx("system", "power", text),
    )
    midi.set_raw_hook(device_learn.handle_raw)
    midi.set_unbound_passthrough(lambda: learn.active)
    midi.set_send_hook(
        lambda device, data: activity.record_tx(device, "midi", describe_midi(data))
    )
    feedback = ExecutorFeedback(
        config,
        client,
        midi,
        dry_run=dry_run,
        topology=topology,
        on_faders=playback.note_snapshot,
    )
    playback.bind_fader_request(feedback.request_fader_block)
    led_holder: dict = {}
    banks = BankState(config)
    bridge = GraphBridge(engine, playback, feedback, led_holder, banks)
    bridge.led_devices = lambda: _fixed_led_devices(engine.config)
    graph = GraphRuntime(bridge)
    graph.banks = banks
    feedback.set_banks(banks)
    banks.add_listener(playback.bank_changed)
    banks.add_listener(feedback.bank_changed)
    banks.add_listener(graph.bank_changed)
    banks.add_listener(
        lambda change: activity.record_rx(
            change.device,
            "bank-change",
            f"Bank {change.active} (angezeigt {change.shown}, {change.source})",
            count=False,
        )
    )
    store.set_banks(banks)
    engine.tick_hook = graph.tick
    # With a stored graph replacing the standard logic, the graph decides when the screen encoders are addressed.
    engine.screen_provider = lambda: bool(graph.signals.get(SIGNAL_ACTIVE, False))
    store.set_graph(graph)
    sv = Services(
        config=config,
        dry_run=dry_run,
        queue=queue,
        client=client,
        activity=activity,
        engine=engine,
        store=store,
        learn=learn,
        device_learn=device_learn,
        topology=topology,
        midi_remote=midi_remote,
        playback=playback,
        hid=hid,
        midi=midi,
        power=power,
        feedback=feedback,
        led_holder=led_holder,
        graph=graph,
        bridge=bridge,
        banks=banks,
        osc=osc,
        osc_out=osc_out,
    )
    graph.load_config(config)
    feedback.set_graph_listener(graph.executor_update)
    feedback.set_graph_targets(graph.executor_targets())
    _wire_learn(sv)
    _wire_connection(sv)
    _register_activate_hooks(sv)
    return sv


def _install_modifier_hooks(sv: Services) -> None:
    """Route held controls to the Fine and Nipple LEDs by their configured bindings."""

    cached: tuple[AppConfig, dict[str, tuple[str, ...]]] | None = None

    def bound(config: AppConfig) -> dict[str, tuple[str, ...]]:
        # Resolving walks every key mapping; the hook fires on each first press
        # and last release, so resolve once per config.
        nonlocal cached
        if cached is None or cached[0] is not config:
            cached = (config, {kind: resolved_controls(config, kind) for kind in (FINE, NIPPLE)})
        return cached[1]

    def control_led(control: str, _pressed: bool) -> None:
        led = sv.led_holder.get("led")
        if led is None or not sv.engine.config.uses_builtin_standard:
            return
        engine = sv.engine
        controls = bound(engine.config)
        for kind, show in ((FINE, led.set_fine), (NIPPLE, led.set_nipple)):
            if control in controls[kind]:
                show(any(engine.is_control_held(name) for name in controls[kind]))

    sv.engine.control_hook = control_led
    sv.engine.screen_modifier_hook = sv.client.set_screen_modifier


async def start_tasks(sv: Services) -> Tasks:
    """Connect, bring the web UI up and start every background task."""

    await sv.client.start()
    sv.midi_remote.start()
    if sv.client.authenticated:
        # Logged in before the service was up: that connect still gets its sync.
        sv.midi_remote.request_sync()
    led_task = asyncio.create_task(
        led_loop(
            sv.engine, sv.client, sv.midi, sv.led_holder, _led_released(sv), sv.bridge.resend_leds
        ),
        name="ma2pi-led",
    )
    try:
        return await _start_remaining(sv, led_task)
    except BaseException:
        led_task.cancel()
        await _cancel(led_task)
        raise


async def _start_remaining(sv: Services, led_task: "asyncio.Task[None]") -> Tasks:
    _install_modifier_hooks(sv)
    sv.web = await start_web(
        sv.config,
        sv.client,
        sv.store,
        sv.learn,
        sv.device_learn,
        sv.activity,
        sv.hid,
        sv.midi,
        sv.midi_remote,
        sv.power,
        graph=sv.graph,
        banks=sv.banks,
    )
    bus = sv.web.bus if sv.web is not None else None
    if bus is not None and hasattr(sv.device_learn, "publish"):
        sv.device_learn.publish = lambda payload: bus.publish(
            {"type": "device_learn", "data": payload}
        )
    return Tasks(
        led=led_task,
        encoder=asyncio.create_task(sv.engine.run_encoder_loop(), name="ma2pi-encoder"),
        hid=asyncio.create_task(sv.hid.run(sv.queue), name="ma2pi-hid"),
        midi=asyncio.create_task(sv.midi.run(sv.queue), name="ma2pi-midi"),
        input=asyncio.create_task(
            process_input(
                sv.queue,
                sv.engine,
                sv.learn,
                bus,
                sv.playback,
                sv.device_learn,
                sv.activity,
                sv.power,
                sv.graph,
                sv.banks,
            ),
            name="ma2pi-input",
        ),
        learn=asyncio.create_task(learn_loop(sv.learn, bus), name="ma2pi-learn"),
        device_learn=asyncio.create_task(
            device_learn_loop(sv.device_learn, bus), name="ma2pi-device-learn"
        ),
        feedback=asyncio.create_task(sv.feedback.run(), name="ma2pi-feedback"),
        osc=asyncio.create_task(sv.osc.run(), name="ma2pi-osc"),
        osc_out=asyncio.create_task(sv.osc_out.run(), name="ma2pi-osc-out"),
    )


async def _cancel(*tasks: "asyncio.Task[None]") -> None:
    for task in tasks:
        if task.done():
            continue
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        except Exception:
            LOGGER.exception("Task %s beim Beenden fehlgeschlagen", task.get_name())


async def shutdown(sv: Services, tasks: Tasks) -> None:
    """Stop the tasks, release held controls, then close in dependency order."""

    client = sv.client
    tasks.input.cancel()
    tasks.hid.cancel()
    tasks.learn.cancel()
    tasks.device_learn.cancel()
    tasks.led.cancel()
    sv.engine.stop()
    tasks.encoder.cancel()
    tasks.feedback.cancel()
    tasks.osc.cancel()
    tasks.osc_out.cancel()
    await _cancel(
        tasks.feedback,
        tasks.input,
        tasks.hid,
        tasks.learn,
        tasks.device_learn,
        tasks.led,
        tasks.encoder,
        tasks.osc,
        tasks.osc_out,
    )
    # Send ASL LED DISABLE before cancelling the midi task (whose finally closes handles).
    led = sv.led_holder.get("led")
    if led is not None:
        await asyncio.to_thread(led.close)
        client.set_led(None)
    tasks.midi.cancel()
    await _cancel(tasks.midi)
    await sv.osc.close()
    await sv.osc_out.close()
    sv.graph.release_all(send=client.authenticated)
    if hasattr(sv.playback, "cleanup"):
        sv.playback.cleanup(send=client.authenticated)
    sv.engine.cleanup(send=client.authenticated)
    # Lets the repeated Note-Offs of the releases above leave first.
    await asyncio.sleep(0.05)
    await sv.midi_remote.close()
    await sv.power.close()
    # OSC already closed above; MSC/command must not outlive the client.
    await client.shutdown()
    if sv.web is not None:
        await sv.web.stop()
    await sv.hid.close()
    await sv.midi.close()


async def _abort_start(sv: Services) -> None:
    """Close what ``start_tasks`` opened when it raises before returning."""

    if sv.web is not None:
        await sv.web.stop()
    await sv.osc.close()
    await sv.osc_out.close()
    await sv.midi_remote.close()
    await sv.hid.close()
    await sv.midi.close()
    await sv.client.shutdown()


async def run_daemon(config: AppConfig, dry_run: bool) -> int:
    setup_logging(config.logging.level)
    LOGGER.info("%s %s startet (dry_run=%s)", PRODUCT_NAME, __version__, dry_run)

    sv = build_services(config, dry_run)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except (NotImplementedError, RuntimeError):  # pragma: no cover
            pass

    tasks: Tasks | None = None
    failure: list[BaseException] = []
    try:
        tasks = await start_tasks(sv)

        def watch(task: "asyncio.Task[None]") -> None:
            if task.cancelled():
                return
            exc = task.exception()
            if exc is not None:
                failure.append(exc)
                LOGGER.error("Hintergrund-Task %s fehlgeschlagen: %s", task.get_name(), exc)
                stop.set()

        for task in tasks.watched():
            task.add_done_callback(watch)
        await stop.wait()
    finally:
        LOGGER.info("Shutdown angefordert")
        if tasks is not None:
            await shutdown(sv, tasks)
        else:
            await _abort_start(sv)
    if failure:
        LOGGER.error("%s wegen Fehler beendet: %s", PRODUCT_NAME, failure[0])
        return 1
    LOGGER.info("%s beendet", PRODUCT_NAME)
    return 0
