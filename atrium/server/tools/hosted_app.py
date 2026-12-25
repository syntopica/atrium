"""The MCP server of one server folder, with its tools."""

from pathlib import Path

from mcp.server import MCPServer

from atrium.server.tools.hosted_search import hosted_search


def hosted_app(data: Path) -> MCPServer:
    """Return a new MCP server over ``data``; it can be served only once."""
    # The library logs every call at INFO.
    app = MCPServer("atrium", log_level="WARNING")
    hosted_search(app, data)
    return app
