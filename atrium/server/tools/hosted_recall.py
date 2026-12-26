"""The `recall` tool of the memory server."""

from pathlib import Path
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.types import ToolAnnotations

from atrium.adapters.rendered_hits import rendered_hits
from atrium.recall.recent_episodes import recent_episodes
from atrium.server.tools.access_note import access_note
from atrium.server.tools.calling_key import calling_key
from atrium.server.tools.check_limit import check_limit
from atrium.server.tools.hosted_project import hosted_project
from atrium.server.tools.refuse_unknown_arguments import refuse_unknown_arguments
from atrium.server.tools.tool_failure import tool_failure
from atrium.store.open_admitted_store import open_admitted_store


def hosted_recall(app: MCPServer, data: Path) -> None:
    """Register `recall` over the server folder ``data`` on ``app``."""

    @app.tool(
        name="recall",
        annotations=ToolAnnotations(
            read_only_hint=True, destructive_hint=False, idempotent_hint=True
        ),
    )
    def run(ctx: Context, project: str, limit: int = 12) -> list[dict[str, Any]]:
        """Return the newest synthesized episodes of ``project`` (limit 1 to 20)."""
        calling_key(ctx, "read")
        refuse_unknown_arguments(ctx, "recall", {"project", "limit"})
        check_limit("limit", limit, 20)
        workspace = hosted_project(ctx, data, project)
        try:
            connection = open_admitted_store(data / "index.sqlite3")
            try:
                found = rendered_hits(
                    recent_episodes(connection, workspace, limit), connection=connection
                )
            finally:
                connection.close()
        except Exception as error:
            raise tool_failure(ctx, "the recall failed", error) from None
        access_note(ctx)["records"] = [item["record_id"] for item in found]
        return found
