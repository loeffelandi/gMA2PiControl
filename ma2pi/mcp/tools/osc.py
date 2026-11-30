"""Read and set the OSC receiver: listener and MSC translation, not command rows."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from ...web.serialize import redacted_config
from ..context import ToolContext
from ..protocol import Tool, ToolError
from ..writing import commit, expected_generation_of

_SETUP_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["expected_generation"],
    "properties": {
        "expected_generation": {"type": "integer"},
        "enabled": {"type": "boolean"},
        "bind": {"type": "string"},
        "port": {"type": "integer", "minimum": 1, "maximum": 65535},
        "msc_enabled": {"type": "boolean"},
        "msc_host": {"type": ["string", "null"]},
        "msc_port": {"type": "integer", "minimum": 6000, "maximum": 6100},
        "mode": {"type": "string", "enum": ["cue", "exec_page"]},
        "protocols": {
            "type": "array",
            "items": {"type": "string", "enum": ["qlab", "cue"]},
        },
    },
}


def osc_tools(ctx: ToolContext) -> list[Tool]:
    """OSC status and the setup that turns messages into Ethernet MSC."""

    return [
        Tool(
            name="osc_get",
            title="OSC",
            description=(
                "Liest den OSC-Empfänger: ob er lauscht, auf welchem Port, und wie MSC "
                "übersetzt wird (an/aus, Host, Port 6000–6100, Art cue oder exec_page, "
                "Protokolle qlab und cue). Befehlszeilen werden nicht zurückgegeben. "
                "Aufrufen, bevor OSC oder MSC eingerichtet wird; die Generation gehört "
                "in osc_setup."
            ),
            input_schema={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            handler=_get(ctx),
            read_only=True,
        ),
        Tool(
            name="osc_setup",
            title="OSC einrichten",
            description=(
                "Schaltet den OSC-Empfänger und die MSC-Übersetzung. mode cue sendet nur "
                "die Cue-Nummer (/cue/12/start oder /cue/12/go). mode exec_page liest "
                "Executor.Seite aus der Adresse (/exec/1.2/cue/12/go) und schickt sie "
                "an den MSC-Port der Konsole. protocols ist qlab, cue oder beides. "
                "msc_host null verwendet den Host der MA2-Verbindung. Befehlszeilen "
                "und allow_commands bleiben unangetastet. Schreibt; braucht mcp.write "
                "und expected_generation aus osc_get."
            ),
            input_schema=_SETUP_SCHEMA,
            handler=_setup(ctx),
        ),
    ]


def _view(ctx: ToolContext) -> dict[str, Any]:
    osc = redacted_config(ctx.config).get("osc", {})
    msc = osc.get("msc", {}) if isinstance(osc, dict) else {}
    return {
        "generation": ctx.generation,
        "enabled": bool(osc.get("enabled")),
        "bind": osc.get("bind"),
        "port": osc.get("port"),
        "msc": {
            "enabled": bool(msc.get("enabled")),
            "host": msc.get("host"),
            "port": msc.get("port"),
            "mode": msc.get("mode"),
            "protocols": list(msc.get("protocols") or []),
        },
    }


def _get(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(_arguments: dict[str, Any]) -> dict[str, Any]:
        return _view(ctx)

    return handle


def _setup(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        patch = _patch(arguments)
        if patch == {"osc": {}} or patch == {"osc": {"msc": {}}}:
            raise ToolError("Nichts zu setzen: mindestens ein Feld angeben.")
        result = await commit(
            ctx,
            tool="osc_setup",
            target="osc",
            patch=patch,
            expected_generation=expected_generation_of(arguments),
        )
        view = _view(ctx)
        view.pop("generation", None)
        result["osc"] = view
        return result

    return handle


def _patch(arguments: dict[str, Any]) -> dict[str, Any]:
    osc: dict[str, Any] = {}
    msc: dict[str, Any] = {}
    if "enabled" in arguments:
        osc["enabled"] = arguments["enabled"]
    if "bind" in arguments:
        osc["bind"] = arguments["bind"]
    if "port" in arguments:
        osc["port"] = arguments["port"]
    if "msc_enabled" in arguments:
        msc["enabled"] = arguments["msc_enabled"]
    if "msc_host" in arguments:
        msc["host"] = arguments["msc_host"]
    if "msc_port" in arguments:
        msc["port"] = arguments["msc_port"]
    if "mode" in arguments:
        msc["mode"] = arguments["mode"]
    if "protocols" in arguments:
        msc["protocols"] = list(arguments["protocols"])
    if msc:
        osc["msc"] = msc
    return {"osc": osc}
