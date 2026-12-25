"""Who the server is and what it expects of this key."""

from atrium.sync.connection import Connection
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError


def read_server_state(connection: Connection) -> tuple[str, bool]:
    """Return the server's id and whether this key is the source key."""
    answer = server_request(connection, "GET", "/sync/state")
    server_id = answer.get("server_id") if isinstance(answer, dict) else None
    if not isinstance(server_id, str) or not isinstance(answer.get("source"), bool):
        raise SyncError("the address does not answer like a memory server")
    return server_id, answer["source"]
