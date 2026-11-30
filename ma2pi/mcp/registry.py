"""The fixed tool list, in the order ``tools/list`` reports it."""

from __future__ import annotations

from collections.abc import Callable

from .context import ToolContext
from .protocol import Tool
from .tools import (
    common_tools,
    mapping_tools,
    scenario_tools,
    wiring_observe_tools,
    wiring_read_tools,
    wiring_validate_tools,
    wiring_write_tools,
)

#: One factory per tool group; the order here is the order clients see.
FACTORIES: tuple[Callable[[ToolContext], list[Tool]], ...] = (
    common_tools,
    scenario_tools,
    mapping_tools,
    wiring_read_tools,
    wiring_validate_tools,
    wiring_observe_tools,
    wiring_write_tools,
)


def build_tools(ctx: ToolContext) -> list[Tool]:
    tools: list[Tool] = []
    for factory in FACTORIES:
        tools.extend(factory(ctx))
    return tools
