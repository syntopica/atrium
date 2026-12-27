"""One authenticated request to the server."""

import json
import re
from http.client import HTTPException
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from atrium.sync.connection import Connection
from atrium.sync.refuse_redirect import RefuseRedirect
from atrium.sync.request_limit_mib import request_limit_mib
from atrium.sync.sync_error import SyncError


def server_request(
    connection: Connection, method: str, path: str, body: Any = None, timeout: float = 120
) -> Any:
    """Return the JSON answer, or ``None`` for an empty one; ``bytes`` are sent as given.

    Raises:
        SyncError: no usable key, a body over the server's limit, a refusal, a
            redirect, no connection, or an answer that is not JSON.
    """
    if not connection.key:
        raise SyncError("no key: set ATRIUM_SERVER_KEY or run `atrium connect` again")
    # A header error from the standard library would quote the key.
    if not re.fullmatch(r"[A-Za-z0-9._~+/=-]{1,512}", connection.key):
        raise SyncError("the key has characters or a length no key has")
    data = body if isinstance(body, bytes | None) else json.dumps(body).encode()
    limit = request_limit_mib(method, path)
    if data is not None and len(data) > limit * 1024 * 1024:
        raise SyncError(f"the request for {path} is over the server's {limit} MiB limit")
    handlers: list[Any] = [RefuseRedirect()]
    if urlsplit(connection.url).scheme == "http":
        handlers.append(ProxyHandler({}))  # plain HTTP is for this machine, never for a proxy
    try:
        request = Request(connection.url + path, data=data, method=method)
        request.add_header("Authorization", f"Bearer {connection.key}")
        request.add_header("Content-Type", "application/json")
        request.add_header("Accept", "application/json, text/event-stream")
        with build_opener(*handlers).open(request, timeout=timeout) as response:
            raw = response.read(16 * 1024 * 1024 + 1)
        if len(raw) > 16 * 1024 * 1024:
            raise SyncError("the server's answer is too large")
        return json.loads(raw) if raw else None
    except HTTPError as error:
        detail = None
        try:
            if error.code == 409:  # noqa: PLR2004 -- the one refusal with something to act on
                detail = json.loads(error.read(65536))
        except (OSError, ValueError, HTTPException):
            pass
        finally:
            error.close()
        raise SyncError(f"the server answered {error.code}", error.code, detail) from None
    except (OSError, ValueError, HTTPException) as error:
        # The name only: the text of these errors can quote what the server sent.
        reason = type(getattr(error, "reason", error)).__name__
        raise SyncError(f"no usable answer from the server ({reason})") from None
