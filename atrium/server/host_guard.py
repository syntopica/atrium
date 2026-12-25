"""The Host and Origin check, for every path the server has."""

from mcp.server.transport_security import TransportSecurityMiddleware, TransportSecuritySettings
from starlette.requests import Request
from starlette.types import ASGIApp, Receive, Scope, Send


class HostGuard:
    """Refuse a foreign Host (421) or Origin (403); the MCP library only guards ``/mcp``."""

    def __init__(self, app: ASGIApp, security: TransportSecuritySettings) -> None:
        """Guard ``app`` with the allowed hosts and origins of ``security``."""
        self.app = app
        self.security = TransportSecurityMiddleware(security)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Check the headers of one request."""
        if scope["type"] == "http":
            # Host names ignore case; the MCP library checks again, byte for byte.
            headers = [(n, v.lower() if n == b"host" else v) for n, v in scope["headers"]]
            scope = {**scope, "headers": headers}
            refusal = await self.security.validate_request(Request(scope))
            if refusal is not None:
                await refusal(scope, receive, send)
                return
        await self.app(scope, receive, send)
