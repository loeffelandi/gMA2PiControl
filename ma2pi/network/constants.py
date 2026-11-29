"""Paths and timings of the network feature."""

from __future__ import annotations

NMCLI = "/usr/bin/nmcli"
PENDING_VERSION = 1
FALLBACK_ADDRESS = "192.168.178.254"
FALLBACK_SUBNET_MASK = "255.255.255.0"
PHASES = frozenset(
    {"activating", "awaiting_confirmation", "confirmed", "rolling_back", "failed"}
)

#: Seconds the UI has to confirm an applied change before it is rolled back.
CONFIRM_TIMEOUT = 180.0
#: Seconds a candidate may take to become active.
ACTIVATION_TIMEOUT = 20.0
#: Pause between the profile write and its activation.
ACTIVATION_DELAY = 0.1
#: Poll interval while waiting for the link to settle.
POLL_INTERVAL = 0.25
