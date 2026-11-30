"""Shared read-only tools: status, controls and hardkeys."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from ... import hardkeys
from ...graph.validate import CONTROL_PORTS
from ...web.devices import device_summary
from ...web.keys import DEVICES_PROVIDER_KEY
from ..context import ToolContext
from ..protocol import Tool

_PORT_ORDER = ("held", "pressed", "released", "delta", "value")
_NO_ARGS: dict[str, Any] = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}


def common_tools(ctx: ToolContext) -> list[Tool]:
    """Status, devices/controls and the hardkey catalog."""

    return [
        _tool(
            "ma2pi_status",
            "Status",
            "Liefert den Laufzeitstatus des Daemons: Verbindung zur grandMA2 "
            "(connected/authenticated), erkannte Geräte, die jüngsten Aktivitätszeilen, "
            "die Konfigurationsgeneration und die aktuellen Werte von mcp.write und "
            "mcp.allow_commands. Enthält keine Geheimnisse (kein Passwort, keine PIN, "
            "kein Token). Aufrufen, um vor dem Lesen oder Schreiben Stand und Rechte "
            "zu prüfen.",
            _status(ctx),
        ),
        _tool(
            "ma2pi_controls",
            "Controls",
            "Liefert alle konfigurierten Geräte mit Profil, Bänken und Bankgröße "
            "(Bank-Offset der Executoren) sowie ihre Controls: Art (button, fader, …), "
            "Encoder-Kennung falls vorhanden, Ports für die Verdrahtung (bei Tasten "
            "held/pressed/released) und LED-Noten. Aufrufen, bevor ein Graph verdrahtet "
            "oder eine Belegung gesetzt wird, um gültige Control-Namen und Anschlüsse "
            "zu kennen.",
            _controls(ctx),
        ),
        _tool(
            "ma2pi_hardkeys",
            "Hardkeys",
            "Liefert die Hardkey-Namen und Aliase, die die Validierung akzeptiert. "
            "Ein Name, der weder Keyname noch Alias ist, fehlt in der Liste und wird "
            "abgelehnt. Aufrufen, bevor ein Hardkey einer Taste oder einem "
            "Graph-Knoten zugewiesen wird.",
            _hardkeys(),
        ),
    ]


def _tool(
    name: str,
    title: str,
    description: str,
    handler: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]],
    schema: dict[str, Any] | None = None,
) -> Tool:
    return Tool(
        name=name,
        title=title,
        description=description,
        input_schema=schema if schema is not None else _NO_ARGS,
        handler=handler,
        read_only=True,
    )


def _ports_for(kind: str) -> list[str]:
    allowed = CONTROL_PORTS.get(kind, frozenset())
    return [name for name in _PORT_ORDER if name in allowed]


def device_summaries(ctx: ToolContext) -> list[dict[str, Any]]:
    provider = ctx.app.get(DEVICES_PROVIDER_KEY)
    if provider is not None:
        return provider()
    return device_summary(ctx.config)


def with_scenario(ctx: ToolContext, payload: dict[str, Any]) -> dict[str, Any]:
    """Mapping and wiring answers name the active scenario."""

    payload["scenario"] = ctx.config.scenario.active
    return payload


def _status(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(_arguments: dict[str, Any]) -> dict[str, Any]:
        snapshot = ctx.status_provider()
        activity = snapshot.get("activity") if isinstance(snapshot, dict) else None
        log = activity.get("log") if isinstance(activity, dict) else []
        mcp = ctx.config.mcp
        return {
            "connected": bool(snapshot.get("connected")) if isinstance(snapshot, dict) else False,
            "authenticated": (
                bool(snapshot.get("authenticated")) if isinstance(snapshot, dict) else False
            ),
            "devices": _status_devices(snapshot if isinstance(snapshot, dict) else {}, ctx),
            "activity": log if isinstance(log, list) else [],
            "generation": ctx.generation,
            "mcp": {"write": mcp.write, "allow_commands": mcp.allow_commands},
        }

    return handle


def _status_devices(snapshot: dict[str, Any], ctx: ToolContext) -> list[dict[str, Any]]:
    presence = snapshot.get("presence")
    if not isinstance(presence, dict) or not presence:
        return [
            {"name": name, "connected": False, "seen": False} for name in ctx.config.devices
        ]
    return [
        {
            "name": name,
            "connected": bool(info.get("connected")) if isinstance(info, dict) else False,
            "seen": bool(info.get("seen")) if isinstance(info, dict) else False,
        }
        for name, info in presence.items()
    ]


def _controls(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(_arguments: dict[str, Any]) -> dict[str, Any]:
        config = ctx.config
        devices = []
        for summary in device_summaries(ctx):
            name = summary["name"]
            settings = config.mapping.device_banks.get(name)
            led = summary.get("led") if isinstance(summary.get("led"), dict) else None
            controls = summary.get("controls") or {}
            banks = controls.get("banks") or []
            inventory = controls.get("inventory") or []
            encoder_ids = _encoder_ids(controls)
            devices.append(
                {
                    "name": name,
                    "profile": summary.get("profile"),
                    "bank_size": summary.get("bank_size"),
                    "software_banks": bool(settings.software_banks) if settings else False,
                    "banks": [{"number": bank["number"]} for bank in banks],
                    "controls": [
                        _control_entry(item, encoder_ids.get(item["id"])) for item in inventory
                    ],
                    "led_notes": led.get("notes") if led else None,
                }
            )
        return {"devices": devices}

    return handle


def _encoder_ids(controls: dict[str, Any]) -> dict[str, int]:
    found: dict[str, int] = {}
    for group in ("encoders", "midi_encoders"):
        for encoder in controls.get(group) or []:
            control = encoder.get("control")
            ident = encoder.get("id")
            if isinstance(control, str) and ident is not None:
                found[control] = ident
    return found


def _control_entry(item: dict[str, Any], encoder_id: int | None) -> dict[str, Any]:
    kind = item["kind"]
    entry: dict[str, Any] = {
        "id": item["id"],
        "kind": kind,
        "ports": _ports_for(kind),
    }
    ident = item.get("encoder_id") if item.get("encoder_id") is not None else encoder_id
    if ident is not None:
        entry["encoder_id"] = ident
    if item.get("label"):
        entry["label"] = item["label"]
    return entry


def _hardkeys() -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(_arguments: dict[str, Any]) -> dict[str, Any]:
        return {
            "names": sorted(hardkeys.KEYNAMES),
            "aliases": dict(sorted(hardkeys.ALIASES.items())),
        }

    return handle
