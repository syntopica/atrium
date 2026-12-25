"""The access key check, in front of everything the server does."""

import logging
from pathlib import Path

from starlette.datastructures import Headers
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from atrium.server.access_key import AccessKey
from atrium.server.failed_attempts import FailedAttempts
from atrium.server.key_digest import key_digest
from atrium.server.read_keys import read_keys
from atrium.server.receipts import Receipts
from atrium.server.server_settings import ServerSettings


class KeyGate:
    """Let a request through only with an active key, set as ``scope["atrium.key"]``.

    It answers before the path, the method, the headers or the body are looked
    at, so a caller without a key learns nothing about them.
    """

    def __init__(
        self, app: ASGIApp, data: Path, settings: ServerSettings, receipts: Receipts
    ) -> None:
        """Guard ``app`` with the keys of the server folder ``data``."""
        self.app = app
        self.data = data
        self.settings = settings
        self.attempts = FailedAttempts()
        self.receipts = receipts
        self.keys: dict[str, AccessKey] = {}
        self.seen: tuple[int, ...] | None = None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Check the key of one request."""
        if scope["type"] == "lifespan":
            await self.app(scope, receive, send)
            return
        if scope["type"] != "http":
            await send({"type": "websocket.close", "code": 1008})
            return
        try:
            keys = self._active_keys()
        except (OSError, ValueError, KeyError, TypeError) as error:
            # The change that broke the file may be a revocation: trust no earlier set.
            logging.getLogger(__name__).error("keys.jsonl unreadable: %s", type(error).__name__)
            await Response(status_code=503)(scope, receive, send)
            return
        headers = Headers(scope=scope).getlist("authorization")
        scheme, _, presented = headers[0].partition(" ") if len(headers) == 1 else ("", "", "")
        key = keys.get(key_digest(presented)) if scheme.lower() == "bearer" else None
        if key is None:
            limited = self.attempts.limited()
            status, reason = (429, "too many attempts") if limited else (401, "unauthorized")
            await JSONResponse({"error": reason}, status)(scope, receive, send)
            return
        self.receipts.record(key.key_id)
        # Set before the permission check, so a forbidden request is logged too.
        scope["atrium.key"] = key
        path = scope["path"]
        if (path == "/sync" or path.startswith("/sync/")) and "sync" not in key.permissions:
            await JSONResponse({"error": "forbidden"}, 403)(scope, receive, send)
            return
        await self.app(scope, receive, send)

    def _active_keys(self) -> dict[str, AccessKey]:
        status = (self.data / "keys.jsonl").stat()
        # ctime: chmod and chown change nothing else here.
        current = (status.st_mtime_ns, status.st_ctime_ns, status.st_size, status.st_ino)
        if current != self.seen:
            self.keys = read_keys(self.data)
            self.seen = current
        return self.keys
