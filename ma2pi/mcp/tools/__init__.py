"""Read-only MCP tools.  Factories return ``list[Tool]``; the route registers them."""

from .common import common_tools
from .wiring import wiring_read_tools

__all__ = ["common_tools", "wiring_read_tools"]
