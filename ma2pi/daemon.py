"""The daemon: wire the services, run the background tasks, shut down in order."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import signal

from . import PRODUCT_NAME, __version__
from .activity import ActivityTracker, describe_midi, record_ma2_frame
from .config import AppConfig
from .config_store import config_paths
from .device_learn import DeviceLearnManager
from .events import DeviceLost, InputEvent
from .feedback import ExecutorFeedback
from .hid_input import HidManager
from .learn import LearnManager
from .led_service import led_loop, led_step
from .logging_setup import setup_logging
from .ma2_client import Ma2Client
from .mapping import MappingEngine
from .midi_input import MidiManager
from .midi_remote_service import MidiRemoteService
from .pipeline import device_learn_loop, learn_loop, process_input
from .playback import PlaybackRouter
from .power import PowerService
from .runtime import ConfigStore
from .topology import ExecutorTopology
from .web_service import start_web

LOGGER = logging.getLogger("ma2pi")


async def run_daemon(config: AppConfig, dry_run: bool) -> int:
    level = config.logging.level
    setup_logging(level)
    LOGGER.info("%s %s startet (dry_run=%s)", PRODUCT_NAME, __version__, dry_run)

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
    playback = PlaybackRouter(engine, client, topology=topology, midi=midi_remote)

    def _release_for_learn(dev: str | None) -> None:
        send = client.authenticated or client.dry_run
        if dev is None:
            playback.cleanup(send=send)
            engine.cleanup(send=send)
        else:
            playback.release_device(dev, send=send)
            engine.release_device(dev, send=send)

    # Global Mapping-Learn intercepts events from every device in process_input,
    # so starting it must release any held controls on all devices.
    learn.on_start = lambda _dev: _release_for_learn(None)
    device_learn.on_start = _release_for_learn
    store.set_playback(playback)
    client.add_connection_lost_callback(engine.on_connection_lost)
    if hasattr(playback, "on_connection_lost"):
        client.add_connection_lost_callback(playback.on_connection_lost)
    hid = HidManager(config)
    midi = MidiManager(config)
    power = PowerService(
        config.power,
        dry_run=dry_run,
        notify=lambda text: client.command(f'Echo "{text}"'),
        record=lambda text: activity.record_rx("system", "power", text),
    )
    midi.set_raw_hook(device_learn.handle_raw)
    midi.set_send_hook(
        lambda device, data: activity.record_tx(device, "midi", describe_midi(data))
    )
    feedback = ExecutorFeedback(
        config, client, midi, dry_run=dry_run, topology=topology
    )
    client.add_connection_lost_callback(feedback.reset)
    # The MIDI remotes are rolled out once per Web Remote connect (a restarted MA
    # or another show comes with a new session), never periodically.
    client.add_connection_established_callback(midi_remote.request_sync)
    led_holder: dict = {}
    store.add_activate_hook(midi_remote.set_config)
    store.add_activate_hook(power.set_config)
    store.add_activate_hook(hid.set_config)
    store.add_activate_hook(midi.set_config)
    store.add_activate_hook(feedback.set_config)
    store.add_activate_hook(learn.set_config)
    store.add_activate_hook(device_learn.set_config)
    store.add_activate_hook(
        lambda cfg: logging.getLogger().setLevel(cfg.logging.level.upper())
    )
    store.add_activate_hook(
        lambda cfg: led_step(cfg, client, midi, led_holder, feedback.resend_device)
    )

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except (NotImplementedError, RuntimeError):  # pragma: no cover
            pass

    await client.start()
    midi_remote.start()
    if client.authenticated:
        # Logged in before the service was up: that connect still gets its sync.
        midi_remote.request_sync()
    led_task = asyncio.create_task(
        led_loop(engine, client, midi, led_holder, feedback.resend_device),
        name="ma2pi-led",
    )
    def _modifier_led(control: str, pressed: bool) -> None:
        led = led_holder.get("led")
        if led is not None and control == engine.config.mapping.resolution.cycle_modifier:
            led.set_fine(pressed)

    engine.modifier_hook = _modifier_led
    engine.screen_modifier_hook = client.set_screen_modifier
    web_service = await start_web(
        config, client, store, learn, device_learn, activity, hid, midi, midi_remote, power
    )
    bus = web_service.bus if web_service is not None else None
    if bus is not None and hasattr(device_learn, "publish"):
        device_learn.publish = lambda payload: bus.publish(
            {"type": "device_learn", "data": payload}
        )
    encoder_task = asyncio.create_task(engine.run_encoder_loop(), name="ma2pi-encoder")
    hid_task = asyncio.create_task(hid.run(queue), name="ma2pi-hid")
    midi_task = asyncio.create_task(midi.run(queue), name="ma2pi-midi")
    input_task = asyncio.create_task(
        process_input(
            queue, engine, learn, bus, playback, device_learn, activity, power
        ),
        name="ma2pi-input",
    )
    learn_task = asyncio.create_task(learn_loop(learn, bus), name="ma2pi-learn")
    device_learn_task = asyncio.create_task(
        device_learn_loop(device_learn, bus), name="ma2pi-device-learn"
    )
    feedback_task = asyncio.create_task(feedback.run(), name="ma2pi-feedback")

    failure: list[BaseException] = []

    def _watch(task: asyncio.Task[None]) -> None:
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            failure.append(exc)
            LOGGER.error("Hintergrund-Task %s fehlgeschlagen: %s", task.get_name(), exc)
            stop.set()

    for task in (
        encoder_task,
        hid_task,
        midi_task,
        input_task,
        learn_task,
        device_learn_task,
        led_task,
        feedback_task,
    ):
        task.add_done_callback(_watch)

    try:
        await stop.wait()
    finally:
        LOGGER.info("Shutdown angefordert")
        input_task.cancel()
        hid_task.cancel()
        learn_task.cancel()
        device_learn_task.cancel()
        led_task.cancel()
        engine.stop()
        encoder_task.cancel()
        feedback_task.cancel()
        for task in (
            feedback_task,
            input_task,
            hid_task,
            learn_task,
            device_learn_task,
            led_task,
            encoder_task,
        ):
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
        # Send ASL LED DISABLE before cancelling midi_task (whose finally closes handles).
        if led_holder.get("led") is not None:
            led_holder["led"].close()
            client.set_led(None)
        midi_task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await midi_task
        if hasattr(playback, "cleanup"):
            playback.cleanup(send=client.authenticated)
        engine.cleanup(send=client.authenticated)
        # Lets the repeated Note-Offs of the releases above leave first.
        await asyncio.sleep(0.05)
        await midi_remote.close()
        await power.close()
        await client.shutdown()
        if web_service is not None:
            await web_service.stop()
        await hid.close()
        await midi.close()
    if failure:
        LOGGER.error("%s wegen Fehler beendet: %s", PRODUCT_NAME, failure[0])
        return 1
    LOGGER.info("%s beendet", PRODUCT_NAME)
    return 0
