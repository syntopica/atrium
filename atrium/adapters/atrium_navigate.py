"""Explicit, provider-backed deep navigation for the local MCP server."""

import os
import sqlite3
from typing import Any, Literal

from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from atrium.adapters.mcp_app import MCP
from atrium.adapters.served_index import INDEX
from atrium.navigate.navigate import navigate


@MCP.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=True
    )
)
def atrium_navigate(
    query: str, provider: Literal["agy"], project: str | None = None, thorough: bool = False
) -> dict[str, Any]:
    """Send a redacted question and curated page summaries and outlines to agy.

    Explicit requests only. Uses provider quota and requires ATRIUM_NAVIGATE_PROVIDER=agy.
    Project is a ranking hint, not a filter on the shared curated notes.
    """
    if os.environ.get("ATRIUM_NAVIGATE_PROVIDER") != "agy":
        raise ToolError("navigation disabled; set ATRIUM_NAVIGATE_PROVIDER=agy to opt in")
    try:
        return navigate(INDEX, query, project, provider=provider, thorough=thorough)
    except (ValueError, RuntimeError) as error:
        raise ToolError(str(error)) from None
    except (OSError, sqlite3.Error):
        raise ToolError("could not read the navigation index") from None
