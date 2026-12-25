"""At most so many requests in progress."""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


class RequestLimit:
    """Answer 503 to the request over the limit, without reading its body."""

    def __init__(self, app: ASGIApp, maximum: int) -> None:
        """Let ``maximum`` requests into ``app`` at a time."""
        self.app = app
        self.maximum = maximum
        self.running = 0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Count one request for as long as it is being worked on."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if self.running >= self.maximum:
            busy = JSONResponse({"error": "busy"}, 503, {"Retry-After": "5"})
            await busy(scope, receive, send)
            return
        self.running += 1
        # A tool thread cannot be cancelled, and this returns only after it has.
        try:
            await self.app(scope, receive, send)
        finally:
            self.running -= 1
