"""Bound the declared and streamed body after authentication."""

from mcp.server.transport_security import RequestBodyLimitMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from atrium.sync.request_limit_mib import request_limit_mib


class RequestBodyLimit:
    """Grant the larger file allowance only to the source computer."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Apply the SDK's buffering and size check with a request-local limit."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope["path"] if scope["atrium.key"].source else ""
        limit = request_limit_mib(scope["method"], path)
        bounded = RequestBodyLimitMiddleware(self.app, max_body_size=limit * 1024 * 1024)
        await bounded(scope, receive, send)
