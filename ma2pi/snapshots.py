"""Runtime snapshots for the web UI: status, device presence, activity."""

from __future__ import annotations

from .activity import ActivityTracker
from .banks import BankState
from .config import AppConfig
from .config.bindings import resolved_bindings
from .hid_input import HidManager
from .ma2_client import Ma2Client
from .midi_input import MidiManager
from .midi_remote_service import MidiRemoteService
from .graph.runtime import GraphRuntime
from .graph.standard import SIGNAL_ACTIVE, SIGNAL_MODE, SIGNAL_MODIFIER
from .power import PowerService
from .runtime import ConfigStore


MODE_SIGNALS = (SIGNAL_MODE, SIGNAL_MODIFIER, SIGNAL_ACTIVE)


def status_snapshot(
    client: Ma2Client,
    store: ConfigStore | None = None,
    activity: ActivityTracker | None = None,
    presence: dict[str, dict] | None = None,
    midi_remote: MidiRemoteService | None = None,
    power: PowerService | None = None,
    graph: GraphRuntime | None = None,
    banks: BankState | None = None,
) -> dict:
    """Runtime status for the UI; never contains credentials."""
    modes = _mode_status(client, graph)
    snapshot = {
        "connected": client.connected,
        "authenticated": client.authenticated,
        "session": client.session,
        "queue_depth": len(client.queue),
        "rate": client.limiter.effective_rate,
        "screen_mode": modes["screen_mode"],
        "screen_modifier_held": modes["screen_modifier_held"],
        "screen_encoder_active": modes["screen_encoder_active"],
        "signals": _signals(client, graph, modes),
        "graphs": graph.status()["graphs"] if graph is not None else {},
        "banks": banks.snapshot() if banks is not None else {},
        "bindings": dict(resolved_bindings(client.config)),
        "frames_sent": client.frames_sent,
        "last_frame_types": list(client.last_frame_types)[-10:],
        "reconnects": client.reconnects,
        "last_error": client.last_error,
        "generation": store.generation if store is not None else 0,
        "busy": store.busy if store is not None else False,
        "activity": (
            activity.snapshot()
            if activity is not None
            else {"devices": {}, "log": []}
        ),
        "presence": presence if presence is not None else {},
        "midi_remote": (
            midi_remote.status() if midi_remote is not None else {"enabled": False}
        ),
        "power": (
            power.status()
            if power is not None
            else {"enabled": False, "available": False, "state": "idle"}
        ),
    }
    return snapshot


def _mode_status(client: Ma2Client, graph: GraphRuntime | None) -> dict[str, bool]:
    """The encoder mode: the built-in implementation, or the graph's signals when it is off."""

    if client.config.graph.standard_scenarios == "on":
        return {
            "screen_mode": client.screen_mode,
            "screen_modifier_held": client.screen_modifier_held,
            "screen_encoder_active": client.screen_encoder_active,
        }
    signals = graph.signals if graph is not None else {}
    return {name: bool(signals.get(name, False)) for name in MODE_SIGNALS}


def _signals(client: Ma2Client, graph: GraphRuntime | None, modes: dict[str, bool]) -> dict:
    signals = dict(graph.signals) if graph is not None else {}
    if client.config.graph.standard_scenarios == "on":
        signals.update(modes)  # the built-in implementation publishes the standard signals
    return signals


def device_presence(
    config: AppConfig,
    seen: set[str],
    hid: HidManager,
    midi: MidiManager,
) -> dict[str, dict]:
    """Per configured device: currently connected and seen since start."""

    open_paths = {**hid.open_devices, **midi.open_devices}
    presence: dict[str, dict] = {}
    for name in config.devices:
        connected = name in open_paths
        if connected:
            seen.add(name)
        presence[name] = {
            "connected": connected,
            "path": open_paths.get(name),
            "seen": name in seen,
        }
    return presence


def activity_event(activity: ActivityTracker) -> dict | None:
    """Drain pending activity into one bounded WebSocket event."""

    entries = activity.take_pending()
    if not entries:
        return None
    return {
        "type": "activity",
        "data": {"devices": activity.devices(), "entries": entries},
    }


def bank_event(change) -> dict:
    """The WebSocket event of one bank change (``BankChange``)."""

    return {
        "type": "bank",
        "data": {
            "device": change.device,
            "active": change.active,
            "shown": change.shown,
            "source": change.source,
        },
    }
