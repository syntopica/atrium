"""The `search` tool of the memory server."""

import logging
from pathlib import Path
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from atrium.adapters.rendered_hits import rendered_hits
from atrium.retrieve.search import search
from atrium.server.tools.calling_key import calling_key
from atrium.store.open_store import open_store


def hosted_search(app: MCPServer, data: Path) -> None:
    """Register `search` over the index of ``data`` on ``app``."""
    index = data / "index.sqlite3"

    @app.tool(
        name="search",
        annotations=ToolAnnotations(
            read_only_hint=True, destructive_hint=False, idempotent_hint=True
        ),
    )
    def run(ctx: Context, query: str, limit: int = 10) -> list[dict[str, Any]] | str:
        """Search the memory for passages that match the words of ``query`` (limit 1 to 20)."""
        calling_key(ctx, "read")
        if not 1 <= limit <= 20:  # noqa: PLR2004 -- the answer spends the caller's context
            raise ToolError(f"limit must be between 1 and 20, got {limit}")
        if not index.exists():
            return "there is nothing to search yet"
        try:
            connection = open_store(index, read_only=True)
            try:
                hits = search(connection, query, limit, "words")
                return rendered_hits(hits, connection=connection)
            finally:
                connection.close()
        except Exception as error:
            # The error text can quote the question, so only its kind is logged.
            logging.getLogger(__name__).error("search failed: %s", type(error).__name__)
            raise ToolError("the search failed") from None
