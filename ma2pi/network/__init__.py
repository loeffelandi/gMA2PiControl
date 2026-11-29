"""Wired IPv4 configuration through NetworkManager (facade).

The daemon never changes network settings directly.  ``nmcli`` is the only
interface to NetworkManager; it is called with a fixed argument vector (no
shell) and a dedicated ``LC_ALL=C`` environment so parsing is deterministic.
The service owns the two-phase apply: a candidate is activated temporarily,
the UI has to confirm it, and otherwise the previous raw IPv4 settings are
restored.  Every name that used to live in ``ma2pi.network`` is re-exported.
"""

from __future__ import annotations

from .constants import ACTIVATION_DELAY, ACTIVATION_TIMEOUT, CONFIRM_TIMEOUT, FALLBACK_ADDRESS, FALLBACK_SUBNET_MASK, NMCLI, PENDING_VERSION, PHASES, POLL_INTERVAL
from .errors import ApplyBusy, LinkDown, NetworkError, NetworkUnavailable, NetworkValidationError, NoPending, PendingCorrupt, PendingExists
from .parsing import mask_to_prefix, prefix_to_mask, split_terse, target_url
from .models import Candidate, CurrentIPv4, InterfaceInfo, LastResult, PendingChange, ProfileInfo, RawIPv4, ValidationResult, fallback_candidate
from .store import PendingStore
from .runner import Runner, SubprocessRunner
from .backend import NetworkManagerBackend
from .service import NetworkService

__all__ = [
    "ACTIVATION_DELAY",
    "ACTIVATION_TIMEOUT",
    "ApplyBusy",
    "CONFIRM_TIMEOUT",
    "Candidate",
    "CurrentIPv4",
    "FALLBACK_ADDRESS",
    "FALLBACK_SUBNET_MASK",
    "InterfaceInfo",
    "LastResult",
    "LinkDown",
    "NMCLI",
    "NetworkError",
    "NetworkManagerBackend",
    "NetworkService",
    "NetworkUnavailable",
    "NetworkValidationError",
    "NoPending",
    "PENDING_VERSION",
    "PHASES",
    "POLL_INTERVAL",
    "PendingChange",
    "PendingCorrupt",
    "PendingExists",
    "PendingStore",
    "ProfileInfo",
    "RawIPv4",
    "Runner",
    "SubprocessRunner",
    "ValidationResult",
    "fallback_candidate",
    "mask_to_prefix",
    "prefix_to_mask",
    "split_terse",
    "target_url",
]
