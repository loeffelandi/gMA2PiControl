"""Global settings that need a restart or carry secrets: ``[web]`` and ``[mcp]``."""

from __future__ import annotations

from .. import limits as lim
from ..scenarios.model import ScenarioSettings
from ..services import McpSettings, WebSettings
from .spec import FieldSpec

_D = WebSettings()

WEB_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec(
        "web.bind", "web", "global", "text", _D.bind, "Bind-Adresse",
        "Adresse, auf der die Oberfläche lauscht. Wirkt erst nach einem Dienstneustart.",
        restart_required=True, advanced=True,
    ),
    FieldSpec(
        "web.port", "web", "global", "integer", _D.port, "Port",
        "Port der Oberfläche. Wirkt erst nach einem Dienstneustart.",
        min=lim.PORT_MIN, max=lim.PORT_MAX, step=1, restart_required=True, advanced=True,
    ),
    FieldSpec(
        "web.pin_enabled", "web", "global", "boolean", _D.pin_enabled, "PIN-Schutz",
        "Schützt API und Oberfläche mit einer numerischen PIN. Die PIN selbst ist nicht Teil des Katalogs.",
    ),
)

_SCENARIO = ScenarioSettings()

SCENARIO_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec(
        "scenario.active", "scenario", "global", "text", _SCENARIO.active, "Aktives Szenario",
        "Kennung des Szenarios, das gerade Belegung und Verdrahtung bestimmt.",
    ),
)

_MCP = McpSettings()

MCP_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec(
        "mcp.write", "mcp", "global", "boolean", _MCP.write, "KI darf speichern",
        "Erlaubt einer KI, Belegungen und Verdrahtung über MCP zu speichern.",
    ),
    FieldSpec(
        "mcp.allow_commands", "mcp", "global", "boolean", _MCP.allow_commands, "Freie MA-Befehle",
        "Damit darf eine KI selbst geschriebene grandMA2-Befehlszeilen auf Tasten und in "
        "Verdrahtungs-Graphen legen. Wirkt nur, wenn „KI darf speichern“ eingeschaltet ist.",
    ),
)
