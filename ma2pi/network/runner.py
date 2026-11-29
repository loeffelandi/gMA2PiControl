"""The ``nmcli`` process runner."""

from __future__ import annotations

import asyncio
import contextlib
from typing import Protocol

from .constants import NMCLI
from .errors import NetworkError, NetworkUnavailable


class Runner(Protocol):
    async def run(self, *args: str, timeout: float = 10.0) -> str: ...


class SubprocessRunner:
    """Run ``nmcli`` with a fixed working environment and no shell."""

    async def run(self, *args: str, timeout: float = 10.0) -> str:
        environment = {
            "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
            "LC_ALL": "C",
            "LANG": "C",
        }
        try:
            process = await asyncio.create_subprocess_exec(
                NMCLI,
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=environment,
            )
        except FileNotFoundError as exc:
            raise NetworkUnavailable("nmcli ist nicht installiert") from exc
        except OSError as exc:
            raise NetworkUnavailable(f"nmcli nicht ausführbar: {exc}") from exc
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout)
        except asyncio.TimeoutError as exc:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            with contextlib.suppress(Exception):
                await process.wait()
            raise NetworkError("nmcli-Zeitüberschreitung") from exc
        if process.returncode != 0:
            detail = stderr.decode("utf-8", "replace").strip()
            lowered = detail.lower()
            if any(
                marker in lowered
                for marker in (
                    "not authorized",
                    "not authorised",
                    "insufficient privileges",
                    "permission denied",
                    "polkit",
                )
            ):
                raise NetworkUnavailable(
                    "NetworkManager-Berechtigung fehlt; Polkit-Regel "
                    "50-ma2pi-network.rules installieren"
                )
            raise NetworkError(detail or f"nmcli endete mit Status {process.returncode}")
        return stdout.decode("utf-8", "replace")
