"""The fixed tool list, in the order ``tools/list`` reports it."""

from __future__ import annotations

from collections.abc import Callable

from .context import ToolContext
from .protocol import Tool

#: One factory per tool group; the order here is the order clients see.
FACTORIES: tuple[Callable[[ToolContext], list[Tool]], ...] = ()


def build_tools(ctx: ToolContext) -> list[Tool]:
    tools: list[Tool] = []
    for factory in FACTORIES:
        tools.extend(factory(ctx))
    return tools
