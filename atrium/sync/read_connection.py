"""The connection `atrium connect` stored."""

import json
from os import environ
from pathlib import Path

from atrium.sync.check_server_url import check_server_url
from atrium.sync.connection import Connection
from atrium.sync.connection_file import connection_file
from atrium.sync.sync_error import SyncError


def read_connection(state: Path) -> Connection:
    """Return it, with ``ATRIUM_SERVER_KEY`` in place of the stored key when set."""
    try:
        document = json.loads(connection_file(state).read_text(encoding="utf-8"))
        url, key = str(document["url"]), document["key"]
        pages = {provider: Path(root) for provider, root in document["pages"].items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise SyncError("not connected: run `atrium connect URL` first") from None
    key = environ.get("ATRIUM_SERVER_KEY", "").strip() or key
    return Connection(check_server_url(url), key, pages)
