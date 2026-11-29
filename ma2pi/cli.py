"""Command line: argument parsing and the one-shot commands."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import dataclasses
import sys
from typing import Sequence

from . import PRODUCT_NAME, __version__
from .config import AppConfig, ConfigError, find_config
from .daemon import run_daemon
from .events import DeviceLost, InputEvent, format_input
from .hid_input import HidManager, format_devices, list_devices
from .logging_setup import setup_logging
from .midi_input import MidiManager, list_midi_devices


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PRODUCT_NAME,
        description=(
            "Cherry POS Keyboard (evdev) und ASL-Encoder (MIDI) über die "
            "grandMA2 Web-Remote-WebSocket-API an onPC anbinden."
        ),
    )
    parser.add_argument("--config", "-c", help="Pfad zur config.toml")
    parser.add_argument(
        "--check-config",
        action="store_true",
        help="Konfiguration validieren und beenden",
    )
    parser.add_argument(
        "--split-config",
        action="store_true",
        help="Profile und Layouts in profiles.d/<Profil>.toml auslagern (mit Backup)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Frames nur loggen, keine WebSocket-Verbindung öffnen",
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Log-Level überschreiben",
    )
    parser.add_argument(
        "--list-devices",
        action="store_true",
        help="Erkannte Eingabegeräte auflisten",
    )
    parser.add_argument(
        "--dump-input",
        action="store_true",
        help="Normalisierte Eingabeereignisse live ausgeben",
    )
    parser.add_argument(
        "--version", action="version", version=f"{PRODUCT_NAME} {__version__}"
    )
    return parser


def _load(args: argparse.Namespace) -> AppConfig:
    return find_config(args.config)


async def run_dump_input(config: AppConfig) -> int:
    from .hid_input import evdev

    setup_logging("DEBUG")
    queue: asyncio.Queue[InputEvent | DeviceLost] = asyncio.Queue()
    hid = HidManager(config)
    midi = MidiManager(config)
    tasks: list[asyncio.Task[None]] = []
    if evdev is not None:
        tasks.append(asyncio.create_task(hid.run(queue), name="ma2pi-hid-dump"))
    tasks.append(asyncio.create_task(midi.run(queue), name="ma2pi-midi-dump"))
    print("Eingabeereignisse (Ctrl-C zum Beenden):", flush=True)
    try:
        while True:
            item = await queue.get()
            if isinstance(item, InputEvent):
                print(format_input(item), flush=True)
            else:
                print(repr(item), flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
        await hid.close()
        await midi.close()
    return 0


def _split_config(config: AppConfig) -> int:
    from .split_config import split_config

    try:
        result = split_config(config)
    except (ConfigError, OSError) as exc:
        print(f"Aufteilen fehlgeschlagen: {exc}", file=sys.stderr)
        return 2
    if not result.changed:
        print("Nichts zu tun: Profile liegen bereits in Dateien (oder es gibt keine).")
        return 0
    print(f"Aufgeteilt: {len(result.profiles)} Profildateien in profiles.d ({config.source_path}).")
    if result.backup:
        print(f"Backup des alten Stands: {result.backup}")
    print("Prüfen mit --check-config, danach den Dienst neu starten.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        config = _load(args)
    except ConfigError as exc:
        print(f"Konfigurationsfehler: {exc}", file=sys.stderr)
        return 2

    if args.check_config:
        print(f"Konfiguration gültig: {config.source_path}")
        if config.profiles_dir is not None:
            print(f"Profildateien geladen: {len(config.profile_files)} ({config.profiles_dir})")
        if config.scenarios_dir is not None:
            print(f"Szenariodateien geladen: {len(config.scenario_files)} ({config.scenarios_dir})")
        return 0

    if args.split_config:
        return _split_config(config)

    if args.list_devices:
        devices = []
        errors = []
        try:
            devices.extend(list_devices())
        except Exception as exc:
            errors.append(f"evdev: {exc}")
        try:
            devices.extend(list_midi_devices())
        except Exception as exc:
            errors.append(f"MIDI: {exc}")
        if not devices:
            for error in errors:
                print(f"Geräte-Enumeration fehlgeschlagen: {error}", file=sys.stderr)
            return 1
        print(format_devices(devices))
        return 0

    if args.dump_input:
        try:
            return asyncio.run(run_dump_input(config))
        except Exception as exc:
            print(f"--dump-input fehlgeschlagen: {exc}", file=sys.stderr)
            return 1

    if args.log_level:
        config = dataclasses.replace(
            config, logging=dataclasses.replace(config.logging, level=args.log_level)
        )

    try:
        return asyncio.run(run_daemon(config, args.dry_run))
    except KeyboardInterrupt:  # pragma: no cover
        return 0
    except ConfigError as exc:
        print(f"Konfigurationsfehler: {exc}", file=sys.stderr)
        return 2
