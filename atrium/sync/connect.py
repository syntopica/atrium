"""Remember a server, once it has answered."""

from collections.abc import Mapping
from os import environ
from pathlib import Path

from atrium.status.publish_json_atomically import publish_json_atomically
from atrium.sync.check_server_url import check_server_url
from atrium.sync.connection import Connection
from atrium.sync.connection_file import connection_file
from atrium.sync.read_server_state import read_server_state
from atrium.sync.sync_error import SyncError


def connect(state: Path, url: str, key: str | None, roots: Mapping[str, Path]) -> None:
    """Write ``<state>/connect.json``; without ``key``, ``ATRIUM_SERVER_KEY`` enters.

    Nothing is written when the server does not answer, so an earlier connection
    stays. Only a ``key`` given here is stored.

    Raises:
        SyncError: a bad address or folder, or no answer from the server.
    """
    url = check_server_url(url)
    pages = {provider: root.expanduser().absolute() for provider, root in roots.items()}
    for provider, root in pages.items():
        if not root.is_dir():
            raise SyncError(f"the --pages folder of {provider} is not a directory")
    entering = key or environ.get("ATRIUM_SERVER_KEY", "").strip()
    read_server_state(Connection(url, entering, pages))
    folders = {provider: str(root) for provider, root in pages.items()}
    # The temporary file it renames into place is 0600 from its creation.
    publish_json_atomically(connection_file(state), {"url": url, "key": key, "pages": folders})
