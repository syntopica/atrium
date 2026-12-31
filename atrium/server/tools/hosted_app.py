"""The MCP server of one server folder, with its tools."""

import os
from pathlib import Path

from mcp.server import MCPServer

from atrium.server.engine import Engine
from atrium.server.feedback.receipts import Receipts
from atrium.server.tools.hosted_context import hosted_context
from atrium.server.tools.hosted_feedback import hosted_feedback
from atrium.server.tools.hosted_file_context import hosted_file_context
from atrium.server.tools.hosted_mcp_server import HostedMcpServer
from atrium.server.tools.hosted_recall import hosted_recall
from atrium.server.tools.hosted_remember import hosted_remember
from atrium.server.tools.hosted_search import hosted_search


def hosted_app(data: Path, engine: Engine) -> MCPServer:
    """Return a new MCP server over ``data``; it can be served only once."""
    # The library logs every call at INFO.
    # A subscriptions/listen stream needs no permission and outlives a revoked key.
    app = HostedMcpServer("atrium", log_level="WARNING", subscriptions=False)
    configured = os.environ.get("ATRIUM_FEEDBACK_DIR")
    receipts = Receipts() if configured else None
    if configured and receipts is not None:
        hosted_feedback(app, data, configured, receipts)
    hosted_context(app, data, engine, receipts)
    hosted_search(app, data, engine)
    hosted_recall(app, data)
    hosted_file_context(app, data)
    hosted_remember(app, data)
    return app
