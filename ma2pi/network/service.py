"""``NetworkService``: the two-phase apply with confirm timer and rollback."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from typing import Any, Awaitable, Callable, Mapping

from .backend import NetworkManagerBackend
from .constants import ACTIVATION_DELAY, ACTIVATION_TIMEOUT, CONFIRM_TIMEOUT, FALLBACK_ADDRESS
from .errors import ApplyBusy, LinkDown, NetworkError, NetworkValidationError, NoPending, PendingCorrupt, PendingExists
from .models import Candidate, CurrentIPv4, LastResult, PendingChange, ProfileInfo, RawIPv4, ValidationResult, fallback_candidate
from .parsing import iso, target_url
from .store import PendingStore
from .validation import validate_static

LOGGER = logging.getLogger("ma2pi.network")


class NetworkService:
    """Own the two-phase apply and the persisted pending state."""

    def __init__(
        self,
        backend: NetworkManagerBackend,
        store: PendingStore,
        *,
        port: int = 8080,
        publish: Callable[[dict[str, Any]], None] | None = None,
        clock: Callable[[], float] | None = None,
        monotonic: Callable[[], float] | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        confirm_timeout: float = CONFIRM_TIMEOUT,
        activation_timeout: float = ACTIVATION_TIMEOUT,
        activation_delay: float = ACTIVATION_DELAY,
    ) -> None:
        self._backend = backend
        self._store = store
        self.port = port
        self.publish = publish
        self._clock = clock or time.time
        # Use monotonic clock in production so NTP jumps cannot trigger or
        # suppress rollbacks; when tests inject ``clock`` without ``monotonic``,
        # share it so fake-clock tests stay deterministic.
        self._mono = monotonic or (clock if clock is not None else time.monotonic)
        self._sleep = sleep
        self._confirm_timeout = confirm_timeout
        self._activation_timeout = activation_timeout
        self._activation_delay = activation_delay
        self._lock = asyncio.Lock()
        self._pending: PendingChange | None = None
        self._mono_deadline: float | None = None
        self._last_result: LastResult | None = None
        self._pending_error: str | None = None
        self._timer: asyncio.Task[None] | None = None
        self._apply_task: asyncio.Task[None] | None = None
        self._apply_in_progress = False

    @property
    def pending(self) -> PendingChange | None:
        return self._pending

    @property
    def busy(self) -> bool:
        return self._lock.locked()

    def _emit(self) -> None:
        if self.publish is None:
            return
        data: dict[str, Any] = {
            "pending": self._pending.to_api() if self._pending else None,
            "last_result": self._last_result.to_api() if self._last_result else None,
        }
        self.publish({"type": "network", "data": data})

    def _cancel_timer(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self._mono_deadline = None

    def _start_timer(self, remaining: float) -> None:
        self._cancel_timer()
        mono_deadline = self._mono() + max(0.0, remaining)
        self._mono_deadline = mono_deadline
        self._timer = asyncio.create_task(
            self._timer_loop(mono_deadline), name="ma2pi-network-rollback"
        )

    async def _timer_loop(self, mono_deadline: float) -> None:
        try:
            while True:
                remaining = mono_deadline - self._mono()
                if remaining <= 0:
                    break
                await self._sleep(remaining)
            async with self._lock:
                pending = self._pending
                if (
                    pending is not None
                    and pending.phase == "awaiting_confirmation"
                    and self._mono_deadline is not None
                    and self._mono_deadline <= self._mono()
                ):
                    await self._rollback_locked(pending, "Bestätigungsfenster abgelaufen")
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - defensive
            LOGGER.error("Netzwerk-Rollback-Timer fehlgeschlagen: %s", exc)

    async def _read_status(
        self, *, interface: str | None = None, local_ip: str | None = None
    ) -> dict[str, Any]:
        available = await self._backend.available()
        if not available:
            return {
                "backend": "networkmanager",
                "available": False,
                "can_manage": False,
                "interface": None,
                "mode": "unknown",
                "current": CurrentIPv4().to_dict(),
                "pending": self._pending.to_api() if self._pending else None,
                "last_result": self._last_result.to_api() if self._last_result else None,
                "self_connection": False,
                "error": self._pending_error or "NetworkManager ist nicht verfügbar",
                "warnings": [],
            }
        info, profile, current = await self._backend.discover(interface)
        if info is None:
            return {
                "backend": "networkmanager",
                "available": True,
                "can_manage": False,
                "interface": None,
                "mode": "unknown",
                "current": current.to_dict(),
                "pending": self._pending.to_api() if self._pending else None,
                "last_result": self._last_result.to_api() if self._last_result else None,
                "self_connection": False,
                "error": "Keine kabelgebundene Schnittstelle gefunden",
                "warnings": [],
            }
        mode = profile.mode if profile is not None else ("dhcp" if current.address else "unknown")
        can_manage = profile is None or profile.method in {"auto", "manual"}
        self_connection = bool(local_ip and current.address == local_ip)
        return {
            "backend": "networkmanager",
            "available": True,
            "can_manage": can_manage,
            "interface": info.to_dict(),
            "mode": mode,
            "current": current.to_dict(),
            "pending": self._pending.to_api() if self._pending else None,
            "last_result": self._last_result.to_api() if self._last_result else None,
            "self_connection": self_connection,
            "error": self._pending_error,
            "warnings": [],
        }

    async def wired_ok(self) -> bool:
        """True when the managed wired interface has a usable IPv4 address."""
        try:
            status = await self._read_status()
        except NetworkError:
            return False
        interface = status.get("interface") or {}
        current = status.get("current") or {}
        return bool(
            status.get("available")
            and interface.get("state") == "connected"
            and current.get("address")
            and current.get("address") != FALLBACK_ADDRESS
            and status.get("mode") in {"dhcp", "static"}
        )

    async def status(self, *, local_ip: str | None = None) -> dict[str, Any]:
        try:
            return await self._read_status(local_ip=local_ip)
        except NetworkError as exc:
            return {
                "backend": "networkmanager",
                "available": False,
                "can_manage": False,
                "interface": None,
                "mode": "unknown",
                "current": CurrentIPv4().to_dict(),
                "pending": self._pending.to_api() if self._pending else None,
                "last_result": self._last_result.to_api() if self._last_result else None,
                "self_connection": False,
                "error": str(exc),
                "warnings": [],
            }

    async def _validate_locked(self, payload: Mapping[str, Any], *, apply: bool) -> ValidationResult:
        if self._pending is not None:
            raise PendingExists("Es wartet bereits eine Netzwerkänderung")
        candidate = Candidate.from_payload(payload)
        info, profile, current = await self._backend.discover()
        if info is None:
            raise NetworkValidationError(
                "interface", "keine kabelgebundene Schnittstelle gefunden"
            )
        if profile is not None and profile.method not in {"auto", "manual"}:
            raise NetworkValidationError(
                "interface", f"Profilmethode '{profile.method}' wird nicht unterstützt"
            )
        warnings: list[str] = []
        if apply and not info.connected:
            raise LinkDown(f"{info.name} hat keinen Link")
        if not info.connected:
            warnings.append("Die Schnittstelle hat aktuell keinen Link.")

        if candidate.mode == "static":
            validate_static(candidate, warnings)
            occupied = await self._backend.all_addresses()
            owner = occupied.get(candidate.address)
            if owner is not None and owner != info.name:
                raise NetworkValidationError(
                    "address", f"Adresse ist bereits auf {owner} konfiguriert"
                )
        target = (
            target_url(candidate.address, self.port)
            if candidate.mode == "static"
            else target_url(current.address, self.port)
        )
        if candidate.mode == "dhcp" and target is None:
            warnings.append(
                "Die neue Adresse wird erst nach dem DHCP-Bezug bekannt."
            )
        return ValidationResult(
            candidate=candidate,
            interface=info,
            profile=profile,
            warnings=tuple(warnings),
            target_url=target,
        )

    async def validate(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        async with self._lock:
            result = await self._validate_locked(payload, apply=False)
        return {
            "valid": True,
            "target_url": result.target_url,
            "warnings": list(result.warnings),
        }

    async def apply(self, payload: Mapping[str, Any]) -> PendingChange:
        if self._pending is not None:
            raise PendingExists("Es wartet bereits eine Netzwerkänderung")
        if self._lock.locked() or self._apply_in_progress:
            raise ApplyBusy("Es läuft bereits ein Netzwerk-Apply")
        self._apply_in_progress = True
        try:
            async with self._lock:
                if self._pending is not None:
                    raise PendingExists("Es wartet bereits eine Netzwerkänderung")
                result = await self._validate_locked(payload, apply=True)
                active = result.profile
                target = await self._backend.ensure_managed_profile(
                    result.interface.name
                )
                same_profile = active is not None and active.uuid == target.uuid
                previous = (
                    active.raw
                    if active is not None
                    else RawIPv4()
                )
                pending = PendingChange(
                    interface=result.interface.name,
                    profile_uuid=target.uuid,
                    profile_name=target.name,
                    created_profile=target.created,
                    previous=previous,
                    candidate=result.candidate,
                    started_at=self._clock(),
                    phase="activating",
                    target_url=result.target_url,
                    previous_profile_uuid=None if same_profile else (active.uuid if active else None),
                    previous_profile_name=None if same_profile else (active.name if active else None),
                )
                try:
                    await asyncio.to_thread(self._store.save, pending)
                except OSError as exc:
                    if target.created:
                        with contextlib.suppress(Exception):
                            await self._backend.delete_profile(target.uuid)
                    raise NetworkError(f"Pending-Zustand nicht schreibbar: {exc}") from exc
                self._pending = pending
                self._pending_error = None
                LOGGER.info(
                    "Netzwerkänderung gestartet: %s %s",
                    pending.interface,
                    pending.candidate.to_dict(),
                )
                self._emit()
                self._apply_task = asyncio.create_task(
                    self._activate(pending, target), name="ma2pi-network-apply"
                )
                return pending
        finally:
            self._apply_in_progress = False

    async def _activate(self, pending: PendingChange, profile: ProfileInfo) -> None:
        await self._sleep(self._activation_delay)
        try:
            await self._backend.stage(pending.candidate, profile)
            address = await self._backend.wait_until(
                pending.candidate, pending.interface, self._activation_timeout
            )
            pending.target_url = target_url(address, self.port) or pending.target_url
        except Exception as exc:
            async with self._lock:
                if self._pending is not pending:
                    return
                await self._rollback_locked(
                    pending, f"Aktivierung fehlgeschlagen: {exc}", status="failed"
                )
            return
        async with self._lock:
            if self._pending is not pending or pending.phase != "activating":
                return
            pending.phase = "awaiting_confirmation"
            pending.deadline = self._clock() + self._confirm_timeout
            try:
                await asyncio.to_thread(self._store.save, pending)
            except OSError as exc:
                await self._rollback_locked(
                    pending, f"Pending-Zustand nicht schreibbar: {exc}"
                )
                return
            self._start_timer(self._confirm_timeout)
            LOGGER.info(
                "Netzwerkänderung aktiviert; Bestätigung bis %s",
                iso(pending.deadline),
            )
            self._emit()

    async def confirm(self, *, local_ip: str | None = None) -> dict[str, Any]:
        async with self._lock:
            pending = self._pending
            if pending is None:
                raise NoPending("Keine offene Netzwerkänderung")
            if pending.phase != "awaiting_confirmation":
                raise PendingExists("Die Änderung ist noch nicht bestätigungsbereit")
            expired = (
                self._mono_deadline <= self._mono()
                if self._mono_deadline is not None
                else (pending.deadline is not None and pending.deadline <= self._clock())
            )
            if expired:
                await self._rollback_locked(
                    pending, "Bestätigungsfenster abgelaufen", status="failed"
                )
                raise NetworkError("Bestätigungsfenster abgelaufen")
            profile = ProfileInfo(
                uuid=pending.profile_uuid,
                name=pending.profile_name,
                method="manual" if pending.candidate.mode == "static" else "auto",
                created=pending.created_profile,
            )
            try:
                await self._backend.persist(pending.candidate, profile)
            except Exception as exc:
                await self._rollback_locked(
                    pending,
                    f"Bestätigung fehlgeschlagen: {exc}",
                    status="failed",
                    persist=True,
                )
                raise NetworkError(f"Bestätigung fehlgeschlagen: {exc}") from exc
            pending.phase = "confirmed"
            try:
                await asyncio.to_thread(self._store.save, pending)
            except OSError as exc:
                await self._rollback_locked(
                    pending,
                    f"Bestätigung nicht speicherbar: {exc}",
                    status="failed",
                    persist=True,
                )
                raise NetworkError(f"Bestätigung nicht speicherbar: {exc}") from exc
            self._cancel_timer()
            with contextlib.suppress(OSError):
                self._store.clear()
            self._pending = None
            self._last_result = LastResult("confirmed", self._clock())
            LOGGER.info("Netzwerkänderung bestätigt")
            self._emit()
        return await self.status(local_ip=local_ip)

    async def rollback(self, *, local_ip: str | None = None) -> dict[str, Any]:
        async with self._lock:
            pending = self._pending
            if pending is None:
                raise NoPending("Keine offene Netzwerkänderung")
            if pending.phase not in {"awaiting_confirmation", "failed"}:
                raise PendingExists("Die Änderung ist noch nicht bestätigungsbereit")
            await self._rollback_locked(pending, "Manueller Rollback")
        return await self.status(local_ip=local_ip)

    async def _apply_fallback_locked(
        self, pending: PendingChange, profile: ProfileInfo, detail: str
    ) -> None:
        """Apply the documented emergency address after a failed rollback."""
        candidate = fallback_candidate()
        await self._backend.stage(candidate, profile)
        temporary = False
        try:
            await self._backend.persist(candidate, profile)
        except Exception as exc:
            temporary = True
            LOGGER.error("Notfall-Adresse nur temporär aktiv: %s", exc)
        suffix = " (nur vorübergehend)" if temporary else ""
        self._cancel_timer()
        with contextlib.suppress(OSError):
            self._store.clear()
        self._pending = None
        self._last_result = LastResult(
            "fallback",
            self._clock(),
            f"{detail}; Notfall-Adresse {FALLBACK_ADDRESS}/24 aktiv{suffix}",
        )
        LOGGER.warning(
            "Notfall-Adresse %s/24 aktiv (%s)", FALLBACK_ADDRESS, detail
        )
        self._emit()

    def _finish_rollback(self, status: str, detail: str) -> None:
        self._cancel_timer()
        with contextlib.suppress(OSError):
            self._store.clear()
        self._pending = None
        self._last_result = LastResult(status, self._clock(), detail)
        LOGGER.warning("Netzwerkänderung zurückgerollt: %s", detail)
        self._emit()

    async def _fallback_or_fail(
        self, pending: PendingChange, profile: ProfileInfo, exc: Exception
    ) -> None:
        """Rollback failed: apply the emergency address or mark the change failed."""
        try:
            await self._apply_fallback_locked(
                pending, profile, f"Rollback fehlgeschlagen: {exc}"
            )
        except Exception as fallback_exc:
            pending.phase = "failed"
            pending.error = str(fallback_exc)
            with contextlib.suppress(OSError):
                self._store.save(pending)
            self._pending = pending
            self._last_result = LastResult(
                "failed",
                self._clock(),
                f"Rollback fehlgeschlagen: {exc}; Notfall-IP fehlgeschlagen: {fallback_exc}",
            )
            self._emit()
            raise NetworkError(
                f"Rollback und Notfall-IP fehlgeschlagen: {exc}; {fallback_exc}"
            ) from fallback_exc

    async def _rollback_to_previous_profile(
        self, pending: PendingChange, status: str, detail: str
    ) -> None:
        """The change used its own profile: reactivate the previous one."""
        assert pending.previous_profile_uuid
        target = ProfileInfo(
            uuid=pending.profile_uuid,
            name=pending.profile_name,
            method="manual" if pending.candidate.mode == "static" else "auto",
            created=pending.created_profile,
        )
        try:
            await self._backend.activate_profile(pending.previous_profile_uuid)
        except Exception as exc:
            await self._fallback_or_fail(pending, target, exc)
            return
        try:
            await self._backend.deactivate_profile(pending.profile_uuid)
            if pending.created_profile:
                await self._backend.delete_profile(pending.profile_uuid)
            else:
                await self._backend.set_autoconnect(pending.profile_uuid, False)
        except Exception as exc:
            LOGGER.warning("Altes ma2pi-Profil konnte nicht entfernt werden: %s", exc)
        self._finish_rollback(status, detail)

    async def _rollback_by_restore(
        self, pending: PendingChange, status: str, detail: str, persist: bool
    ) -> None:
        """The change edited the previous profile in place: restore its raw IPv4."""
        profile = ProfileInfo(
            uuid=pending.profile_uuid,
            name=pending.profile_name,
            method=pending.previous.method,
            addresses=pending.previous.addresses,
            gateway=pending.previous.gateway,
            dns=pending.previous.dns,
            ignore_auto_dns=pending.previous.ignore_auto_dns,
            created=pending.created_profile,
        )
        try:
            await self._backend.restore(pending.previous, profile, persist=persist)
        except Exception as exc:
            await self._fallback_or_fail(pending, profile, exc)
            return
        self._finish_rollback(status, detail)

    async def _rollback_locked(
        self,
        pending: PendingChange,
        detail: str,
        *,
        status: str = "rolled_back",
        persist: bool = False,
    ) -> None:
        pending.phase = "rolling_back"
        pending.error = None
        with contextlib.suppress(OSError):
            self._store.save(pending)
        self._emit()
        if (
            pending.previous_profile_uuid
            and pending.previous_profile_uuid != pending.profile_uuid
        ):
            await self._rollback_to_previous_profile(pending, status, detail)
        else:
            await self._rollback_by_restore(pending, status, detail, persist)

    async def resume(self) -> None:
        """Recover a persisted pending change after a service start."""
        async with self._lock:
            try:
                pending = self._store.load()
            except PendingCorrupt as exc:
                self._pending_error = str(exc)
                self._last_result = LastResult("failed", self._clock(), str(exc))
                LOGGER.error("Netzwerk-Pending-Zustand beschädigt: %s", exc)
                return
            self._pending = pending
            if pending is None:
                return
            if pending.phase == "confirmed":
                with contextlib.suppress(OSError):
                    self._store.clear()
                self._pending = None
                return
            if pending.phase in {"activating", "rolling_back", "failed"}:
                try:
                    await self._rollback_locked(
                        pending, "Unterbrochene Netzwerkänderung beim Start"
                    )
                except NetworkError as exc:
                    LOGGER.error("Rollback beim Start fehlgeschlagen: %s", exc)
                return
            if pending.phase == "awaiting_confirmation":
                if pending.deadline is not None and pending.deadline <= self._clock():
                    try:
                        await self._rollback_locked(
                            pending, "Bestätigungsfenster beim Start abgelaufen"
                        )
                    except NetworkError as exc:
                        LOGGER.error("Rollback beim Start fehlgeschlagen: %s", exc)
                else:
                    remaining = (
                        min(
                            self._confirm_timeout,
                            max(0.0, pending.deadline - self._clock()),
                        )
                        if pending.deadline is not None
                        else 0.0
                    )
                    self._start_timer(remaining)
                    self._emit()

    async def close(self) -> None:
        self._cancel_timer()
        if self._apply_task is not None:
            self._apply_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._apply_task
            self._apply_task = None
