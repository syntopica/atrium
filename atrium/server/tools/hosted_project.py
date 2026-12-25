"""The workspace behind the project name a tool was given."""

from pathlib import Path
from typing import Any

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError

from atrium.server.hosted_refusal_error import HostedRefusalError
from atrium.server.resolve_project import resolve_project
from atrium.server.tools.tool_failure import tool_failure
from atrium.store.open_store import open_store


def hosted_project(ctx: Context[Any, Any], data: Path, name: str) -> str:
    """Look ``name`` up among the stored projects; it is never a path on this disk.

    Raises:
        ToolError: no project or several have that name, or the index fails.
    """
    index = data / "index.sqlite3"
    if not index.exists():
        raise ToolError("no project has that name")
    try:
        connection = open_store(index, read_only=True)
        try:
            return resolve_project(connection, name)
        finally:
            connection.close()
    except HostedRefusalError as error:
        raise ToolError(str(error)) from None
    except Exception as error:
        raise tool_failure(ctx, "the project lookup failed", error) from None
