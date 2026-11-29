"""Model Context Protocol JSON-RPC layer (no HTTP route)."""

from .protocol import McpResponse, Tool, ToolError, handle

__all__ = ["McpResponse", "Tool", "ToolError", "handle"]
