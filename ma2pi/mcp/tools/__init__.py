"""MCP tools.  Factories return ``list[Tool]``; the registry puts them in order."""

from .common import common_tools
from .mapping import mapping_tools
from .scenarios import scenario_tools
from .wiring import wiring_read_tools
from .wiring_observe import wiring_observe_tools
from .wiring_write import wiring_validate_tools, wiring_write_tools

__all__ = [
    "common_tools",
    "mapping_tools",
    "scenario_tools",
    "wiring_observe_tools",
    "wiring_read_tools",
    "wiring_validate_tools",
    "wiring_write_tools",
]
