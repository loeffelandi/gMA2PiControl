"""``NetworkManagerBackend``: reads and writes IPv4 profiles through ``nmcli``."""

from __future__ import annotations

import asyncio
from typing import Mapping

from .constants import POLL_INTERVAL
from .errors import NetworkError
from .models import Candidate, CurrentIPv4, InterfaceInfo, ProfileInfo, RawIPv4
from .parsing import first_line, parse_interface, prefix_to_mask, split_lines, split_terse, split_values
from .runner import Runner, SubprocessRunner


class NetworkManagerBackend:
    """Read and write the wired IPv4 profile through ``nmcli``."""

    def __init__(self, runner: Runner | None = None, *, sleep=asyncio.sleep) -> None:
        self._runner = runner or SubprocessRunner()
        self._sleep = sleep

    async def _run(self, *args: str, timeout: float = 10.0) -> str:
        return await self._runner.run(*args, timeout=timeout)

    async def _values(self, *args: str) -> str:
        return await self._run("-g", *args)

    async def available(self) -> bool:
        try:
            await self._run("-t", "-f", "STATE", "general", timeout=5.0)
        except NetworkError:
            return False
        return True

    async def devices(self) -> list[dict[str, str]]:
        text = await self._run(
            "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"
        )
        result: list[dict[str, str]] = []
        for line in split_lines(text):
            fields = split_terse(line)
            if len(fields) < 4:
                continue
            result.append(
                {
                    "device": fields[0],
                    "type": fields[1],
                    "state": fields[2],
                    "connection": fields[3],
                }
            )
        return result

    @staticmethod
    def _is_wired(device: Mapping[str, str]) -> bool:
        name = device.get("device", "")
        return (
            device.get("type") == "ethernet"
            and not name.startswith(
                ("lo", "docker", "veth", "br-", "virbr", "tun", "tap")
            )
        )

    async def _gateway(self, interface: str) -> str:
        return first_line(await self._values("IP4.GATEWAY", "device", "show", interface)) or ""

    async def select_interface(self) -> InterfaceInfo | None:
        wired = [item for item in await self.devices() if self._is_wired(item)]
        if not wired:
            return None

        candidates: list[InterfaceInfo] = []
        with_gateway: list[InterfaceInfo] = []
        for item in wired:
            info = InterfaceInfo(
                name=item["device"],
                type=item["type"],
                state=item["state"],
                connection=item["connection"] or None,
            )
            candidates.append(info)
            if info.connected and await self._gateway(info.name):
                with_gateway.append(info)
        if with_gateway:
            return with_gateway[0]
        connected = [item for item in candidates if item.connected]
        return connected[0] if connected else candidates[0]

    async def _connection_rows(self, *, active: bool) -> list[list[str]]:
        args = ["-t", "-f", "NAME,UUID,TYPE,DEVICE", "connection", "show"]
        if active:
            args.append("--active")
        text = await self._run(*args)
        return [split_terse(line) for line in split_lines(text)]

    async def _profile_fields(
        self, name: str, uuid: str, *, created: bool = False
    ) -> ProfileInfo:
        method = first_line(
            await self._values("ipv4.method", "connection", "show", "uuid", uuid)
        ) or "auto"
        addresses = split_values(
            await self._values("ipv4.addresses", "connection", "show", "uuid", uuid)
        )
        gateway = first_line(
            await self._values("ipv4.gateway", "connection", "show", "uuid", uuid)
        ) or ""
        dns = split_values(
            await self._values("ipv4.dns", "connection", "show", "uuid", uuid)
        )
        ignore_auto_dns = (
            first_line(
                await self._values(
                    "ipv4.ignore-auto-dns", "connection", "show", "uuid", uuid
                )
            )
            == "yes"
        )
        return ProfileInfo(
            uuid=uuid,
            name=name,
            method=method,
            addresses=addresses,
            gateway=gateway,
            dns=dns,
            ignore_auto_dns=ignore_auto_dns,
            created=created,
        )

    async def profile_by_name(self, name: str) -> ProfileInfo | None:
        rows = await self._connection_rows(active=False)
        for row in rows:
            if (
                len(row) >= 4
                and row[0] == name
                and row[2] in {"802-3-ethernet", "ethernet"}
            ):
                return await self._profile_fields(row[0], row[1])
        return None

    async def read_profile(self, interface: str) -> ProfileInfo | None:
        rows = await self._connection_rows(active=True)
        chosen: list[str] | None = None
        for row in rows:
            if (
                len(row) >= 4
                and row[3] == interface
                and row[2] in {"802-3-ethernet", "ethernet"}
            ):
                chosen = row
                break
        if chosen is None:
            rows = await self._connection_rows(active=False)
            for row in rows:
                if len(row) < 4 or row[2] not in {"802-3-ethernet", "ethernet"}:
                    continue
                if row[3] == interface:
                    chosen = row
                    break
                if row[3] == "":
                    owner = first_line(
                        await self._values(
                            "connection.interface-name",
                            "connection",
                            "show",
                            "uuid",
                            row[1],
                        )
                    ) or ""
                    if owner in ("", interface):
                        chosen = row
                        break
        if chosen is None:
            return None
        return await self._profile_fields(chosen[0], chosen[1])

    async def current_values(
        self, interface: str, profile: ProfileInfo | None
    ) -> CurrentIPv4:
        addresses = split_values(
            await self._values("IP4.ADDRESS", "device", "show", interface)
        )
        gateway = first_line(
            await self._values("IP4.GATEWAY", "device", "show", interface)
        )
        dns = split_values(await self._values("IP4.DNS", "device", "show", interface))
        parsed = parse_interface(addresses[0]) if addresses else None
        if parsed is None:
            return CurrentIPv4(gateway=gateway or None, dns=dns)
        address, prefix = parsed
        return CurrentIPv4(
            address=address,
            subnet_mask=prefix_to_mask(prefix),
            gateway=gateway or None,
            dns=dns,
        )

    async def discover(
        self, interface: str | None = None
    ) -> tuple[InterfaceInfo | None, ProfileInfo | None, CurrentIPv4]:
        info = (
            InterfaceInfo(name=interface, type="ethernet", state="unknown")
            if interface
            else await self.select_interface()
        )
        if info is None:
            return None, None, CurrentIPv4()
        profile = await self.read_profile(info.name)
        current = await self.current_values(info.name, profile)
        return info, profile, current

    async def all_addresses(self) -> dict[str, str]:
        """Map IPv4 addresses to the interface that owns them."""
        result: dict[str, str] = {}
        for device in await self.devices():
            name = device.get("device", "")
            if not name:
                continue
            for value in split_values(
                await self._values("IP4.ADDRESS", "device", "show", name)
            ):
                parsed = parse_interface(value)
                if parsed is not None:
                    result[parsed[0]] = name
        return result

    @staticmethod
    def _candidate_args(candidate: Candidate) -> list[str]:
        if candidate.mode == "dhcp":
            return [
                "ipv4.method",
                "auto",
                "ipv4.addresses",
                "",
                "ipv4.gateway",
                "",
                "ipv4.dns",
                "",
                "ipv4.ignore-auto-dns",
                "no",
            ]
        prefix = candidate.prefix
        return [
            "ipv4.method",
            "manual",
            "ipv4.addresses",
            f"{candidate.address}/{prefix}",
            "ipv4.gateway",
            candidate.gateway or "",
            "ipv4.dns",
            " ".join(candidate.dns),
            "ipv4.ignore-auto-dns",
            "yes",
        ]

    @staticmethod
    def _raw_args(raw: RawIPv4) -> list[str]:
        return [
            "ipv4.method",
            raw.method,
            "ipv4.addresses",
            " ".join(raw.addresses),
            "ipv4.gateway",
            raw.gateway,
            "ipv4.dns",
            " ".join(raw.dns),
            "ipv4.ignore-auto-dns",
            "yes" if raw.ignore_auto_dns else "no",
        ]

    async def create_profile(self, interface: str) -> ProfileInfo:
        name = f"ma2pi-{interface}"
        await self._run(
            "connection",
            "add",
            "type",
            "ethernet",
            "ifname",
            interface,
            "con-name",
            name,
            "autoconnect",
            "no",
            "connection.autoconnect-priority",
            "100",
            "ipv4.method",
            "auto",
        )
        profile = await self.profile_by_name(name)
        if profile is None:
            raise NetworkError("Neues Netzwerkprofil hat keine UUID")
        return ProfileInfo(
            uuid=profile.uuid,
            name=profile.name,
            method=profile.method,
            addresses=profile.addresses,
            gateway=profile.gateway,
            dns=profile.dns,
            ignore_auto_dns=profile.ignore_auto_dns,
            created=True,
        )

    async def ensure_managed_profile(self, interface: str) -> ProfileInfo:
        """Return the persistent ma2pi profile, creating it if needed.

        OS-managed profiles (netplan, distribution defaults) are never modified:
        netplan can regenerate or remove them on reload.  A dedicated profile
        with a higher autoconnect priority keeps the UI change stable.
        """
        name = f"ma2pi-{interface}"
        existing = await self.profile_by_name(name)
        if existing is not None:
            return existing
        return await self.create_profile(interface)

    async def activate_profile(self, uuid: str) -> None:
        await self._run("connection", "up", "uuid", uuid, timeout=30.0)

    async def deactivate_profile(self, uuid: str) -> None:
        try:
            await self._run("connection", "down", "uuid", uuid, timeout=15.0)
        except NetworkError:
            # Already inactive is the normal case during rollback.
            pass

    async def set_autoconnect(self, uuid: str, enabled: bool) -> None:
        await self._run(
            "connection",
            "modify",
            "uuid",
            uuid,
            "connection.autoconnect",
            "yes" if enabled else "no",
        )

    async def delete_profile(self, uuid: str) -> None:
        await self._run("connection", "delete", "uuid", uuid)

    async def stage(self, candidate: Candidate, profile: ProfileInfo) -> None:
        await self._run(
            "connection",
            "modify",
            "--temporary",
            "uuid",
            profile.uuid,
            *self._candidate_args(candidate),
        )
        await self._run("connection", "up", "uuid", profile.uuid, timeout=30.0)

    async def persist(self, candidate: Candidate, profile: ProfileInfo) -> None:
        await self._run(
            "connection",
            "modify",
            "uuid",
            profile.uuid,
            *self._candidate_args(candidate),
            "connection.autoconnect",
            "yes",
            "connection.autoconnect-priority",
            "100",
        )

    async def restore(
        self, raw: RawIPv4, profile: ProfileInfo, *, persist: bool = False
    ) -> None:
        if profile.created:
            await self._run("connection", "delete", "uuid", profile.uuid)
            return
        args = ["connection", "modify"]
        if not persist:
            args.append("--temporary")
        args.extend(["uuid", profile.uuid, *self._raw_args(raw)])
        await self._run(*args)
        await self._run("connection", "up", "uuid", profile.uuid, timeout=30.0)

    async def wait_until(
        self, candidate: Candidate, interface: str, timeout: float
    ) -> str:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while True:
            addresses = split_values(
                await self._values("IP4.ADDRESS", "device", "show", interface)
            )
            parsed = [parse_interface(value) for value in addresses]
            parsed = [item for item in parsed if item is not None]
            if candidate.mode == "static":
                for address, _ in parsed:
                    if address == candidate.address:
                        return address
            elif parsed:
                return parsed[0][0]
            if loop.time() >= deadline:
                raise NetworkError(
                    "Aktivierung lieferte keine passende IPv4-Adresse"
                )
            await self._sleep(POLL_INTERVAL)
