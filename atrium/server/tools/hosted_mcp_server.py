"""An MCP server that tells the access log which tool ran and how it ended."""

from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import UnexpectedToolError

from atrium.server.tools.access_note import access_note


class HostedMcpServer(MCPServer):
    """The protocol answers 200 to a refused or failed call; the log must not."""

    async def call_tool(
        self, name: str, arguments: dict[str, Any], context: Context[Any, Any] | None = None
    ) -> Any:
        """Run the tool and note its name, or ``other`` for one that does not exist."""
        note = {} if context is None else access_note(context)
        note["operation"] = (
            name
            if name in ("context", "search", "recall", "file_context", "remember", "feedback")
            else "other"
        )
        try:
            return await super().call_tool(name, arguments, context)
        except UnexpectedToolError:
            note["status"] = 500
            raise
        except Exception:
            note.setdefault("status", 400)
            raise
