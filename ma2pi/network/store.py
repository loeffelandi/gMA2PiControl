"""Atomic JSON persistence of the open network change."""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
from pathlib import Path

from .constants import PENDING_VERSION
from .errors import PendingCorrupt
from .models import PendingChange


class PendingStore:
    """Atomic JSON persistence for the single open network change."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    def load(self) -> PendingChange | None:
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise PendingCorrupt(f"Pending-Datei nicht lesbar: {exc}") from exc
        try:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("JSON-Objekt erwartet")
            if int(data.get("version", 0)) != PENDING_VERSION:
                raise ValueError("unbekannte Schema-Version")
            return PendingChange.from_dict(data)
        except (ValueError, KeyError, TypeError) as exc:
            raise PendingCorrupt(f"Pending-Datei beschädigt: {exc}") from exc

    def save(self, pending: PendingChange) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o750)
        payload = json.dumps(pending.to_dict(), indent=2, sort_keys=True) + "\n"
        fd, tmp_name = tempfile.mkstemp(
            dir=self.path.parent, prefix=".network-pending-", suffix=".tmp"
        )
        tmp = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.path)
            self._fsync_dir()
        except BaseException:
            with contextlib.suppress(OSError):
                tmp.unlink()
            raise

    def clear(self) -> None:
        with contextlib.suppress(FileNotFoundError):
            self.path.unlink()
            self._fsync_dir()

    def _fsync_dir(self) -> None:
        try:
            fd = os.open(self.path.parent, os.O_RDONLY)
        except OSError:
            return
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
