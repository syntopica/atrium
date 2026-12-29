"""The `search` tool of the memory server."""

import logging
import sqlite3
from pathlib import Path
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.types import ToolAnnotations

from atrium.adapters.rendered_hits import rendered_hits
from atrium.retrieve.search import search
from atrium.serve.live_dense_generation import live_dense_generation
from atrium.server.engine import Engine
from atrium.server.locked_embedder import LockedEmbedder
from atrium.server.tools.access_note import access_note
from atrium.server.tools.calling_key import calling_key
from atrium.server.tools.check_limit import check_limit
from atrium.server.tools.check_question import check_question
from atrium.server.tools.hosted_project import hosted_project
from atrium.server.tools.refuse_unknown_arguments import refuse_unknown_arguments
from atrium.server.tools.tool_failure import tool_failure
from atrium.store.open_admitted_store import open_admitted_store
from atrium.store.read_snapshot import read_snapshot


def hosted_search(app: MCPServer, data: Path, engine: Engine) -> None:
    """Register `search` over the index of ``data`` on ``app``."""

    @app.tool(
        name="search",
        annotations=ToolAnnotations(
            read_only_hint=True, destructive_hint=False, idempotent_hint=True
        ),
    )
    def run(
        ctx: Context, query: str, limit: int = 10, project: str | None = None
    ) -> list[dict[str, Any]] | str:
        """Search the memory for passages that match ``query`` (limit 1 to 20)."""
        calling_key(ctx, "read")
        refuse_unknown_arguments(ctx, "search", {"query", "limit", "project"})
        check_question(query)
        check_limit("limit", limit, 20)
        workspace = None if project is None else hosted_project(ctx, data, project)
        if not engine.index.exists():
            return "there is nothing to search yet"
        try:
            connection = open_admitted_store(engine.index)
            try:
                with read_snapshot(connection):
                    hits = None
                    if engine.embedder is not None:
                        embedder = LockedEmbedder(engine.embedder, engine.lock)
                        try:
                            matrix = None
                            if engine.holder is not None:
                                # Also starts the rebuild of a matrix the index moved past.
                                live = live_dense_generation(engine.index)
                                matrix = engine.holder.current(live)[0]
                            hits = search(
                                connection,
                                query,
                                limit,
                                "auto",
                                embedder=embedder,
                                workspace=workspace,
                                matrix=matrix,
                            )
                        except sqlite3.Error:
                            raise
                        except Exception as error:
                            # The words still answer; the text of the error can quote the question.
                            logging.getLogger(__name__).error(
                                "semantic search failed: %s", type(error).__name__
                            )
                    if hits is None:
                        hits = search(connection, query, limit, "words", workspace=workspace)
                    found = rendered_hits(hits, connection=connection)
            finally:
                connection.close()
        except Exception as error:
            raise tool_failure(ctx, "the search failed", error) from None
        access_note(ctx)["records"] = [item["record_id"] for item in found]
        return found
