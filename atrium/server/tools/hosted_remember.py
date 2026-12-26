"""The `remember` tool of the memory server."""

from pathlib import Path
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from atrium.server.hosted_refusal_error import HostedRefusalError
from atrium.server.save_hosted_memory import save_hosted_memory
from atrium.server.save_quota import SaveQuota
from atrium.server.tools.access_note import access_note
from atrium.server.tools.calling_key import calling_key
from atrium.server.tools.refuse_unknown_arguments import refuse_unknown_arguments
from atrium.server.tools.tool_failure import tool_failure
from atrium.session.invalid_synthesis_error import InvalidSynthesisError
from atrium.store.open_store import open_store


def hosted_remember(app: MCPServer, data: Path) -> None:
    """Register `remember` over the server folder ``data`` on ``app``."""
    quota = SaveQuota()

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
        refuse_unknown_arguments(
            ctx, "remember", {"project", "title", "summary", "facts", "open_ends"}
        )
        payload = {
            "title": title,
            "summary": summary,
            "facts": facts or [],
            "open_ends": open_ends or [],
        }
        try:
            connection = open_store(data / "index.sqlite3")
            try:
                receipt = save_hosted_memory(data, connection, payload, project, key, quota=quota)
            finally:
                connection.close()
        except (HostedRefusalError, InvalidSynthesisError) as error:
            raise ToolError(str(error)) from None
        except Exception as error:
            raise tool_failure(ctx, "the memory was not saved", error) from None
        access_note(ctx)["records"] = [receipt["record_id"]]
        return receipt
