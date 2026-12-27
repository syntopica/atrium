"""The `file_context` tool of the memory server."""

from pathlib import Path
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.types import ToolAnnotations

from atrium.recall.file_phrase import file_phrase
from atrium.recall.rendered_file_episodes import rendered_file_episodes
from atrium.server.tools.access_note import access_note
from atrium.server.tools.calling_key import calling_key
from atrium.server.tools.check_limit import check_limit
from atrium.server.tools.check_question import check_question
from atrium.server.tools.hosted_project import hosted_project
from atrium.server.tools.refuse_unknown_arguments import refuse_unknown_arguments
from atrium.server.tools.tool_failure import tool_failure
from atrium.store.open_admitted_store import open_admitted_store


def hosted_file_context(app: MCPServer, data: Path) -> None:
    """Register `file_context` over the server folder ``data`` on ``app``."""

    @app.tool(
        name="file_context",
        annotations=ToolAnnotations(
            read_only_hint=True, destructive_hint=False, idempotent_hint=True
        ),
    )
    def run(ctx: Context, project: str, file: str, limit: int = 3) -> list[dict[str, Any]]:
        """Return the newest episodes of ``project`` that name ``file`` (limit 1 to 20).

        ``file`` is its path inside the project; it is never opened.
        """
        calling_key(ctx, "read")
        refuse_unknown_arguments(ctx, "file_context", {"project", "file", "limit"})
        check_question(file)
        check_limit("limit", limit, 20)
        workspace = hosted_project(ctx, data, project)
        phrase = file_phrase(file)
        if phrase is None:
            return []
        try:
            connection = open_admitted_store(data / "index.sqlite3")
            try:
                found = rendered_file_episodes(connection, workspace, phrase, limit)
            finally:
                connection.close()
        except Exception as error:
            raise tool_failure(ctx, "the file lookup failed", error) from None
        access_note(ctx)["records"] = [item["record_id"] for item in found]
        return found
