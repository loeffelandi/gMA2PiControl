"""Immutable data models of the network feature."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .constants import FALLBACK_ADDRESS, FALLBACK_SUBNET_MASK, PENDING_VERSION, PHASES
from .errors import NetworkValidationError, PendingCorrupt
from .parsing import iso, mask_to_prefix


@dataclass(frozen=True)
class InterfaceInfo:
    name: str
    type: str
    state: str
    connection: str | None = None

    @property
    def connected(self) -> bool:
        return self.state == "connected"

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state,
            "connection": self.connection,
        }


@dataclass(frozen=True)
class RawIPv4:
    method: str = "auto"
    addresses: tuple[str, ...] = ()
    gateway: str = ""
    dns: tuple[str, ...] = ()
    ignore_auto_dns: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "method": self.method,
            "addresses": list(self.addresses),
            "gateway": self.gateway,
            "dns": list(self.dns),
            "ignore_auto_dns": self.ignore_auto_dns,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "RawIPv4":
        return cls(
            method=str(data.get("method", "auto")),
            addresses=tuple(str(item) for item in data.get("addresses", [])),
            gateway=str(data.get("gateway", "")),
            dns=tuple(str(item) for item in data.get("dns", [])),
            ignore_auto_dns=bool(data.get("ignore_auto_dns", False)),
        )


@dataclass(frozen=True)
class ProfileInfo:
    uuid: str
    name: str
    method: str
    addresses: tuple[str, ...] = ()
    gateway: str = ""
    dns: tuple[str, ...] = ()
    ignore_auto_dns: bool = False
    created: bool = False

    @property
    def mode(self) -> str:
        if self.method == "auto":
            return "dhcp"
        if self.method == "manual":
            return "static"
        return self.method

    @property
    def raw(self) -> RawIPv4:
        return RawIPv4(
            method=self.method,
            addresses=self.addresses,
            gateway=self.gateway,
            dns=self.dns,
            ignore_auto_dns=self.ignore_auto_dns,
        )


@dataclass(frozen=True)
class CurrentIPv4:
    address: str | None = None
    subnet_mask: str | None = None
    gateway: str | None = None
    dns: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "address": self.address,
            "subnet_mask": self.subnet_mask,
            "gateway": self.gateway,
            "dns": list(self.dns),
        }


@dataclass(frozen=True)
class Candidate:
    mode: str
    address: str | None = None
    subnet_mask: str | None = None
    gateway: str | None = None
    dns: tuple[str, ...] = ()

    @property
    def prefix(self) -> int:
        if not self.subnet_mask:
            raise NetworkValidationError("subnet_mask", "Subnetzmaske fehlt")
        return mask_to_prefix(self.subnet_mask)

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "address": self.address,
            "subnet_mask": self.subnet_mask,
            "gateway": self.gateway,
            "dns": list(self.dns),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Candidate":
        dns = data.get("dns") or ()
        if isinstance(dns, str):
            dns = tuple(item for item in dns.replace(",", " ").split() if item)
        return cls(
            mode=str(data.get("mode", "")),
            address=str(data["address"]) if data.get("address") else None,
            subnet_mask=str(data["subnet_mask"]) if data.get("subnet_mask") else None,
            gateway=str(data["gateway"]) if data.get("gateway") else None,
            dns=tuple(str(item) for item in dns),
        )

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> "Candidate":
        if not isinstance(payload, Mapping):
            raise NetworkValidationError("body", "JSON-Objekt erwartet")
        allowed = {"mode", "address", "subnet_mask", "gateway", "dns"}
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise NetworkValidationError("body", f"unbekannte Felder: {', '.join(unknown)}")
        mode = payload.get("mode")
        if mode not in {"dhcp", "static"}:
            raise NetworkValidationError("mode", "muss 'dhcp' oder 'static' sein")
        static_keys = ("address", "subnet_mask", "gateway", "dns")
        if mode == "dhcp":
            present = [
                key
                for key in static_keys
                if payload.get(key) not in (None, "", [])
            ]
            if present:
                raise NetworkValidationError(
                    "mode", "im DHCP-Modus sind keine statischen Felder erlaubt"
                )
            return cls(mode="dhcp")
        address = payload.get("address")
        subnet_mask = payload.get("subnet_mask")
        if not isinstance(address, str) or not address.strip():
            raise NetworkValidationError("address", "IPv4-Adresse fehlt")
        if not isinstance(subnet_mask, str) or not subnet_mask.strip():
            raise NetworkValidationError("subnet_mask", "Subnetzmaske fehlt")
        gateway = payload.get("gateway")
        if gateway is not None and not isinstance(gateway, str):
            raise NetworkValidationError("gateway", "muss eine Zeichenkette sein")
        dns = payload.get("dns")
        if dns is None:
            dns = []
        if isinstance(dns, str):
            dns = [item for item in dns.replace(",", " ").split() if item]
        if not isinstance(dns, (list, tuple)):
            raise NetworkValidationError("dns", "muss eine Liste sein")
        normalized_gateway = None
        if isinstance(gateway, str):
            normalized_gateway = gateway.strip() or None
        return cls(
            mode="static",
            address=address.strip(),
            subnet_mask=subnet_mask.strip(),
            gateway=normalized_gateway,
            dns=tuple(str(item).strip() for item in dns if str(item).strip()),
        )


@dataclass
class PendingChange:
    interface: str
    profile_uuid: str
    profile_name: str
    created_profile: bool
    previous: RawIPv4
    candidate: Candidate
    started_at: float
    phase: str = "activating"
    deadline: float | None = None
    target_url: str | None = None
    error: str | None = None
    previous_profile_uuid: str | None = None
    previous_profile_name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": PENDING_VERSION,
            "interface": self.interface,
            "profile_uuid": self.profile_uuid,
            "profile_name": self.profile_name,
            "created_profile": self.created_profile,
            "previous": self.previous.to_dict(),
            "candidate": self.candidate.to_dict(),
            "started_at": self.started_at,
            "deadline": self.deadline,
            "phase": self.phase,
            "target_url": self.target_url,
            "error": self.error,
            "previous_profile_uuid": self.previous_profile_uuid,
            "previous_profile_name": self.previous_profile_name,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PendingChange":
        phase = str(data.get("phase", ""))
        if phase not in PHASES:
            raise PendingCorrupt(f"unbekannte Phase: {phase}")
        deadline = data.get("deadline")
        return cls(
            interface=str(data["interface"]),
            profile_uuid=str(data["profile_uuid"]),
            profile_name=str(data.get("profile_name", "")),
            created_profile=bool(data.get("created_profile", False)),
            previous=RawIPv4.from_dict(data["previous"]),
            candidate=Candidate.from_dict(data["candidate"]),
            started_at=float(data["started_at"]),
            phase=phase,
            deadline=float(deadline) if deadline is not None else None,
            target_url=str(data["target_url"]) if data.get("target_url") else None,
            error=str(data["error"]) if data.get("error") else None,
            previous_profile_uuid=(
                str(data["previous_profile_uuid"])
                if data.get("previous_profile_uuid")
                else None
            ),
            previous_profile_name=(
                str(data["previous_profile_name"])
                if data.get("previous_profile_name")
                else None
            ),
        )

    def to_api(self) -> dict[str, Any]:
        return {
            **self.candidate.to_dict(),
            "phase": self.phase,
            "started_at": iso(self.started_at),
            "deadline": iso(self.deadline),
            "target_url": self.target_url,
            "error": self.error,
        }


@dataclass(frozen=True)
class LastResult:
    status: str
    at: float
    detail: str | None = None

    def to_api(self) -> dict[str, Any]:
        return {"status": self.status, "at": iso(self.at), "detail": self.detail}


def fallback_candidate() -> Candidate:
    """Last-resort static address when even the previous config fails."""
    return Candidate(
        mode="static",
        address=FALLBACK_ADDRESS,
        subnet_mask=FALLBACK_SUBNET_MASK,
        gateway=None,
        dns=(),
    )


@dataclass(frozen=True)
class ValidationResult:
    candidate: Candidate
    interface: InterfaceInfo
    profile: ProfileInfo | None
    warnings: tuple[str, ...] = ()
    target_url: str | None = None
