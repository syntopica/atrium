"""Log every request that presented a valid key."""

import time
from datetime import UTC, datetime
from pathlib import Path

from starlette.routing import BaseRoute, Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from atrium.server.access_entry import AccessEntry
from atrium.server.append_access import append_access


class AccessLogger:
    """Stands outside the key check, which names the key in the scope."""

    def __init__(self, app: ASGIApp, data: Path, routes: list[BaseRoute]) -> None:
        """Log the requests of ``app`` into the server folder ``data``."""
        self.app = app
        self.data = data
        self.routes = routes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Time one request and write its line before its answer is complete."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        note = scope["atrium.access"] = {}
        at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        started = time.monotonic()
        status, size, written = 500, 0, False

        def write() -> None:
            nonlocal written
            if written or "atrium.key" not in scope:
                return
            written = True
            entry = AccessEntry(
                at=at,
                key=scope["atrium.key"].name,
                operation=note.get("operation") or self._route(scope["path"]),
                status=note.get("status", status) if status == 200 else status,  # noqa: PLR2004
                record_ids=note.get("records", []),
                milliseconds=round((time.monotonic() - started) * 1000),
                bytes=size,
            )
            append_access(self.data, entry)

        async def watched(message: Message) -> None:
            nonlocal status, size
            if message["type"] == "http.response.start":
                status = message["status"]
            elif message["type"] == "http.response.body":
                size += len(message.get("body", b""))
                if not message.get("more_body", False):
                    write()
            await send(message)

        try:
            await self.app(scope, receive, watched)
        finally:
            write()

    def _route(self, path: str) -> str:
        """Name the route, never the path a caller chose."""
        for route in self.routes:
            if isinstance(route, Route) and route.path_regex.match(path):
                return route.path
        return "other"
