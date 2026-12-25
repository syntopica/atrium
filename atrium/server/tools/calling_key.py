"""The key behind a tool call, with its permission checked."""

from typing import Any

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError

from atrium.server.access_key import AccessKey


def calling_key(ctx: Context[Any, Any], permission: str) -> AccessKey:
    """Return the key of this request; every tool calls this first.

    Raises:
        ToolError: the key lacks ``permission``, or the call did not come over HTTP.
    """
    request = ctx.request_context.request
    key: AccessKey | None = None if request is None else request.scope.get("atrium.key")
    if key is None or permission not in key.permissions:
        raise ToolError(f"this key needs the {permission} permission")
    return key
