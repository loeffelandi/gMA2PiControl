"""Network errors the API maps to documented answers."""

from __future__ import annotations


class NetworkError(RuntimeError):
    """A network operation failed."""


class NetworkUnavailable(NetworkError):
    """NetworkManager, ``nmcli`` or the required permission is unavailable."""


class NetworkValidationError(NetworkError):
    """A candidate is invalid; ``field`` names the offending input."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field
        self.message = message


class ApplyBusy(NetworkError):
    """Another network apply is already running."""


class PendingExists(NetworkError):
    """A change is already waiting for confirmation."""


class NoPending(NetworkError):
    """There is no open change to confirm or roll back."""


class LinkDown(NetworkError):
    """The managed interface has no carrier."""


class PendingCorrupt(NetworkError):
    """The persisted pending state cannot be read."""
