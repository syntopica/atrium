"""The MCP server of one server folder, with its tools."""

from pathlib import Path

from mcp.server import MCPServer

from atrium.server.tools.hosted_remember import hosted_remember
from atrium.server.tools.hosted_search import hosted_search


def hosted_app(data: Path) -> MCPServer:
    """Return a new MCP server over ``data``; it can be served only once."""
    # The library logs every call at INFO.
    # A subscriptions/listen stream needs no permission and outlives a revoked key.
    app = MCPServer("atrium", log_level="WARNING", subscriptions=False)
    hosted_search(app, data)
    hosted_remember(app, data)
    return app
