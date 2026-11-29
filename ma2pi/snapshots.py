"""Runtime snapshots for the web UI: status, device presence, activity."""

from __future__ import annotations

from .activity import ActivityTracker
from .config import AppConfig
from .config.bindings import resolved_bindings
from .hid_input import HidManager
from .ma2_client import Ma2Client
from .midi_input import MidiManager
from .midi_remote_service import MidiRemoteService
from .power import PowerService
from .runtime import ConfigStore


def status_snapshot(
    client: Ma2Client,
    store: ConfigStore | None = None,
    activity: ActivityTracker | None = None,
    presence: dict[str, dict] | None = None,
    midi_remote: MidiRemoteService | None = None,
    power: PowerService | None = None,
) -> dict:
    """Runtime status for the UI; never contains credentials."""
    snapshot = {
        "connected": client.connected,
        "authenticated": client.authenticated,
        "session": client.session,
        "queue_depth": len(client.queue),
        "rate": client.limiter.effective_rate,
        "screen_mode": client.screen_mode,
        "screen_modifier_held": client.screen_modifier_held,
        "screen_encoder_active": client.screen_encoder_active,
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
