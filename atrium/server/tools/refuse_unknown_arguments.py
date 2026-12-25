"""Refuse an argument a tool does not take."""

from typing import Any

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError


def refuse_unknown_arguments(ctx: Context[Any, Any], tool: str, known: set[str]) -> None:
    """The library drops an argument it does not know, and the caller would not learn it.

    Raises:
        ToolError: the call has an argument outside ``known``.
    """
    given = (ctx.request_context.params or {}).get("arguments") or {}
    unknown = sorted(set(given) - known)
    if unknown:
        raise ToolError(f"{tool} takes no argument {', '.join(unknown)}")
