"""Where a tool leaves what the access log should say about its call."""

from typing import Any

from mcp.server.mcpserver import Context


def access_note(ctx: Context[Any, Any]) -> dict[str, Any]:
    """Return the note of this request; a throwaway one outside HTTP."""
    request = ctx.request_context.request
    note: dict[str, Any] = {} if request is None else request.scope.get("atrium.access", {})
    return note
