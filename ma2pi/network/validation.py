"""Pure validation of a static IPv4 candidate (no I/O)."""

from __future__ import annotations

import ipaddress

from .errors import NetworkValidationError
from .models import Candidate
from .parsing import mask_to_prefix


def _unusable(address: ipaddress.IPv4Address) -> bool:
    return (
        address.is_unspecified
        or address.is_loopback
        or address.is_multicast
        or address.is_reserved
        or str(address) == "255.255.255.255"
    )


def _parse_ipv4(field: str, value: str, message: str) -> ipaddress.IPv4Address:
    try:
        return ipaddress.IPv4Address(value)
    except ValueError as exc:
        raise NetworkValidationError(field, message) from exc


def _is_network_edge(
    address: ipaddress.IPv4Address, network: ipaddress.IPv4Network, prefix: int
) -> bool:
    return prefix <= 30 and address in (
        network.network_address,
        network.broadcast_address,
    )


def _check_address(
    candidate: Candidate, warnings: list[str]
) -> tuple[ipaddress.IPv4Address, ipaddress.IPv4Network, int]:
    assert candidate.address is not None
    assert candidate.subnet_mask is not None
    address = _parse_ipv4("address", candidate.address, "keine gültige IPv4-Adresse")
    if _unusable(address):
        raise NetworkValidationError("address", "Adresse ist nicht zulässig")
    if address.is_link_local:
        warnings.append("Link-Local-Adressen sind nur für direkte Verbindungen geeignet.")
    prefix = mask_to_prefix(candidate.subnet_mask)
    if not 1 <= prefix <= 32:
        raise NetworkValidationError("subnet_mask", "Prefix muss zwischen 1 und 32 liegen")
    network = ipaddress.IPv4Network(f"{address}/{prefix}", strict=False)
    if _is_network_edge(address, network, prefix):
        raise NetworkValidationError("address", "Adresse ist Netz- oder Broadcast-Adresse")
    return address, network, prefix


def _check_gateway(
    value: str,
    address: ipaddress.IPv4Address,
    network: ipaddress.IPv4Network,
    prefix: int,
) -> None:
    gateway = _parse_ipv4("gateway", value, "keine gültige IPv4-Adresse")
    if _unusable(gateway):
        raise NetworkValidationError("gateway", "Gateway-Adresse ist nicht zulässig")
    if gateway not in network:
        raise NetworkValidationError("gateway", "Gateway liegt nicht im gewählten Subnetz")
    if gateway == address:
        raise NetworkValidationError("gateway", "Gateway darf nicht die Host-Adresse sein")
    if _is_network_edge(gateway, network, prefix):
        raise NetworkValidationError("gateway", "Gateway ist Netz- oder Broadcast-Adresse")
    if prefix == 32:
        raise NetworkValidationError("gateway", "Bei /32 ist kein Gateway möglich")


def _check_dns(servers: tuple[str, ...]) -> None:
    if len(servers) > 3:
        raise NetworkValidationError("dns", "höchstens drei DNS-Server erlaubt")
    seen: set[str] = set()
    for value in servers:
        resolver = _parse_ipv4(
            "dns", value, f"'{value}' ist keine gültige IPv4-Adresse"
        )
        if _unusable(resolver):
            raise NetworkValidationError("dns", "DNS-Adresse ist nicht zulässig")
        if value in seen:
            raise NetworkValidationError("dns", "DNS-Einträge müssen eindeutig sein")
        seen.add(value)


def validate_static(candidate: Candidate, warnings: list[str]) -> None:
    """Check a static candidate; raise ``NetworkValidationError`` or add warnings."""
    address, network, prefix = _check_address(candidate, warnings)
    if candidate.gateway:
        _check_gateway(candidate.gateway, address, network, prefix)
    else:
        warnings.append("Ohne Gateway wird keine Standardroute gesetzt.")
    _check_dns(candidate.dns)
    if not candidate.dns:
        warnings.append("Es ist kein DNS-Server konfiguriert.")
