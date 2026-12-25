"""The address and page folders of the earlier connection."""

import json
from pathlib import Path

from atrium.sync.check_server_url import check_server_url
from atrium.sync.connection_file import connection_file
from atrium.sync.sync_error import SyncError


def stored_connection(state: Path) -> tuple[str | None, dict[str, Path]]:
    """Return the normalised address and the folder by provider.

    No file, a damaged one or one with a refused address is no earlier
    connection: ``(None, {})``.
    """
    try:
        document = json.loads(connection_file(state).read_text(encoding="utf-8"))
        url = check_server_url(str(document["url"]))
        return url, {provider: Path(root) for provider, root in document["pages"].items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, SyncError):
        return None, {}
