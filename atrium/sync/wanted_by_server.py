"""Ask the server which of some digests it wants."""

from atrium.sync.connection import Connection
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError


def wanted_by_server(connection: Connection, digests: dict[str, str]) -> set[str]:
    """Return the job keys of ``digests`` it lacks, or that this computer may replace.

    Raises:
        SyncError: no answer, or one that is not understood.
    """
    answer = server_request(connection, "POST", "/sync/have", {"digests": digests})
    wanted = answer.get("wanted") if isinstance(answer, dict) else None
    if not isinstance(wanted, list):
        raise SyncError("the server's answer to the comparison is not understood")
    return digests.keys() & set(wanted)
