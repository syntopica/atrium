"""At most so many requests in progress."""

from collections import Counter, defaultdict, deque
from math import ceil
from time import monotonic

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


class RequestLimit:
    """Answer 503 to the request over the limit, without reading its body."""

    max_per_minute = 120

    def __init__(self, app: ASGIApp, maximum: int) -> None:
        """Let ``maximum`` requests into ``app`` at a time."""
        self.app = app
        self.maximum = maximum
        self.running = 0
        self.per_key: Counter[str] = Counter()
        self.requests: dict[str, deque[float]] = defaultdict(deque)

    def _retry_after(self, key_id: str) -> int:
        now = monotonic()
        requests = self.requests[key_id]
        while requests and requests[0] <= now - 60:
            requests.popleft()
        if len(requests) >= self.max_per_minute:
            return max(1, ceil(requests[0] + 60 - now))
        requests.append(now)
        return 0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Count one request for as long as it is being worked on."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        key_id = scope["atrium.key"].key_id
        if self.running >= self.maximum or self.per_key[key_id] >= max(1, self.maximum // 2):
            busy = JSONResponse({"error": "busy"}, 503, {"Retry-After": "5"})
            await busy(scope, receive, send)
            return
        if scope["path"] == "/mcp" and (retry := self._retry_after(key_id)):
            limited = JSONResponse({"error": "too many requests"}, 429, {"Retry-After": str(retry)})
            await limited(scope, receive, send)
            return
        self.running += 1
        self.per_key[key_id] += 1
        # A tool thread cannot be cancelled, and this returns only after it has.
        try:
            await self.app(scope, receive, send)
        finally:
            self.running -= 1
            self.per_key[key_id] -= 1
