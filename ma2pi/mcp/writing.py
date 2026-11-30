"""The one path every MCP write tool takes into ``ConfigStore.apply``."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from ..config import ConfigError
from ..runtime import ApplyBusy, StaleConfig
from .boundary import new_commands, violations
from .context import ToolContext
from .protocol import ToolError

LOGGER = logging.getLogger("ma2pi.mcp")


def expected_generation_of(arguments: Mapping[str, Any]) -> int:
    value = arguments.get("expected_generation")
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolError(
            "expected_generation fehlt: die Generation aus dem letzten Lesen angeben "
            "(wiring_overview, mapping_get oder ma2pi_status)."
        )
    return value


def check_write_allowed(ctx: ToolContext) -> None:
    if not ctx.config.mcp.write:
        raise ToolError(
            "Schreiben über MCP ist ausgeschaltet. In den Einstellungen unter "
            "„KI-Zugriff (MCP)“ den Schalter mcp.write einschalten."
        )


def _stale(current: int, given: int) -> str:
    return (
        f"Veraltet: die aktuelle Generation ist {current}, übergeben wurde {given}. "
        "Neu lesen und den Entwurf darauf aufbauen."
    )


def check_generation(ctx: ToolContext, given: int) -> None:
    """Refuse a write that was planned on an older configuration."""

    if given != ctx.store.generation:
        raise ToolError(_stale(ctx.store.generation, given))


async def commit(
    ctx: ToolContext,
    *,
    tool: str,
    target: str,
    patch: dict[str, Any],
    expected_generation: int,
    skip_boundary: bool = False,
) -> dict[str, Any]:
    """Apply ``patch`` for ``tool`` or raise a :class:`ToolError` that says why not.

    ``skip_boundary`` is only for ``scenario_activate``: ``scenario.active`` is
    otherwise outside the mapping/graph write boundary.
    """

    check_write_allowed(ctx)
    outside = [] if skip_boundary else violations(patch)
    if outside:
        raise ToolError(f"Außerhalb dessen, was MCP ändern darf: {', '.join(outside)}")
    store = ctx.store
    check_generation(ctx, expected_generation)
    try:
        candidate = store.validate(patch)
    except (ConfigError, ValueError) as exc:
        raise ToolError(f"Ungültig: {exc}") from exc
    added = new_commands(ctx.config, candidate)
    if added and not ctx.config.mcp.allow_commands:
        where = ", ".join(sorted(added))
        raise ToolError(
            f"Freie MA-Befehle ({where}) dürfen nur mit mcp.allow_commands gesetzt werden. "
            "Der Schalter steht in den Einstellungen unter „KI-Zugriff (MCP)“."
        )
    try:
        await store.apply(patch, expected_generation=expected_generation)
    except StaleConfig as exc:
        raise ToolError(_stale(exc.current, exc.expected)) from exc
    except ApplyBusy as exc:
        raise ToolError("Ein anderes Speichern läuft gerade. Gleich noch einmal versuchen.") from exc
    except (ConfigError, ValueError) as exc:
        raise ToolError(f"Ungültig: {exc}") from exc
    ctx.bus.publish({"type": "config", "data": {"generation": store.generation}})
    LOGGER.info(
        "MCP-Schreibvorgang: %s %s (Generation %d)%s",
        tool,
        target,
        store.generation,
        "".join(f"; Befehl {where}: {text!r}" for where, text in sorted(added.items())),
    )
    return {"generation": store.generation, "target": target}
