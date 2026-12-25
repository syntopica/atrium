"""Refuse a number outside a tool's limit."""

from mcp.server.mcpserver.exceptions import ToolError


def check_limit(name: str, value: int, maximum: int) -> None:
    """The answer spends the caller's context, so nothing is capped silently.

    Raises:
        ToolError: ``value`` is below 1 or above ``maximum``.
    """
    if not 1 <= value <= maximum:
        raise ToolError(f"{name} must be between 1 and {maximum}, got {value}")
