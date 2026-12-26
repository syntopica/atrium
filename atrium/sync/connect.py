"""Remember a server, once it has answered."""

from collections.abc import Mapping
from os import environ
from pathlib import Path

from atrium.status.publish_json_atomically import publish_json_atomically
from atrium.sync.check_server_url import check_server_url
from atrium.sync.connection import Connection
from atrium.sync.connection_file import connection_file
from atrium.sync.read_server_state import read_server_state
from atrium.sync.stored_connection import stored_connection
from atrium.sync.sync_error import SyncError


def connect(state: Path, url: str, key: str | None, roots: Mapping[str, Path]) -> str | None:
    """Write ``<state>/connect.json``; without ``key``, ``ATRIUM_SERVER_KEY`` enters.

    Without ``roots``, the page folders of the earlier connection are kept when
    it was to this same address; folders chosen for one server never go to
    another. The returned line says which of the two happened, if either.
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
    note = None
    earlier_url, earlier = stored_connection(state)
    if not pages and earlier:
        names = ", ".join(sorted(earlier))
        if earlier_url == url:
            # A kept folder may be unmounted today: it is not checked again.
            pages = earlier
            note = f"kept the page folders of: {names}"
        else:
            note = (
                f"the page folders of the earlier server were not kept ({names}): "
                "`--pages` gives them again"
            )
    elif earlier_url == url and (dropped := sorted(earlier.keys() - pages.keys())):
        note = (
            f"no longer mapped: {', '.join(dropped)}; "
            "their pages already on the server are not removed"
        )
    entering = key or environ.get("ATRIUM_SERVER_KEY", "").strip()
    read_server_state(Connection(url, entering, pages))
    folders = {provider: str(root) for provider, root in pages.items()}
    # The temporary file it renames into place is 0600 from its creation.
    publish_json_atomically(connection_file(state), {"url": url, "key": key, "pages": folders})
    return note
