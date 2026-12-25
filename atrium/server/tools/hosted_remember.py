"""The `remember` tool of the memory server."""

import logging
from pathlib import Path
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from atrium.server.hosted_refusal_error import HostedRefusalError
from atrium.server.save_hosted_memory import save_hosted_memory
from atrium.server.tools.calling_key import calling_key
from atrium.session.invalid_synthesis_error import InvalidSynthesisError
from atrium.store.open_store import open_store


def hosted_remember(app: MCPServer, data: Path) -> None:
    """Register `remember` over the server folder ``data`` on ``app``."""

    @app.tool(
        name="remember",
        annotations=ToolAnnotations(
            read_only_hint=False, destructive_hint=False, idempotent_hint=True
        ),
    )
    def run(  # noqa: PLR0913, PLR0917 -- the tool's arguments
        ctx: Context,
        project: str,
        title: str,
        summary: str,
        facts: list[str] | None = None,
        open_ends: list[str] | None = None,
    ) -> dict[str, Any]:
        """Keep one statement about ``project``; the owner reviews it before it counts."""
        key = calling_key(ctx, "remember")
        # The library drops an argument it does not know, and the caller would not learn it.
        given = (ctx.request_context.params or {}).get("arguments") or {}
        unknown = sorted(set(given) - {"project", "title", "summary", "facts", "open_ends"})
        if unknown:
            raise ToolError(f"remember takes no argument {', '.join(unknown)}")
        payload = {
            "title": title,
            "summary": summary,
            "facts": facts or [],
            "open_ends": open_ends or [],
        }
        try:
            connection = open_store(data / "index.sqlite3")
            try:
                return save_hosted_memory(data, connection, payload, project, key)
            finally:
                connection.close()
        except (HostedRefusalError, InvalidSynthesisError) as error:
            raise ToolError(str(error)) from None
        except Exception as error:
            # The error text can quote the memory, so only its kind is logged.
            logging.getLogger(__name__).error("remember failed: %s", type(error).__name__)
            raise ToolError("the memory was not saved") from None
