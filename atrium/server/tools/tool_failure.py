"""Turn an unexpected error inside a tool into a safe answer."""

import logging
from typing import Any

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError

from atrium.server.tools.access_note import access_note


def tool_failure(ctx: Context[Any, Any], message: str, error: Exception) -> ToolError:
    """Return the error to raise; the caller and the log learn no detail."""
    # The error text can quote a question or a memory, so only its kind is logged.
    logging.getLogger(__name__).error("%s: %s", message, type(error).__name__)
    access_note(ctx)["status"] = 500
    return ToolError(message)
