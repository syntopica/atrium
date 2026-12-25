"""Ask the server which of the known digests it lacks."""

from atrium.sync.connection import Connection
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError
from atrium.sync.sync_state import SyncState


def compare_records(connection: Connection, state: SyncState) -> None:
    """Unsettle every record the server wants, so this pass sends it."""
    known = [(job_key, entry[1]) for job_key, entry in state.records.items() if entry[1]]
    for start in range(0, len(known), 5000):
        digests = dict(known[start : start + 5000])
        answer = server_request(connection, "POST", "/sync/have", {"digests": digests})
        wanted = answer.get("wanted") if isinstance(answer, dict) else None
        if not isinstance(wanted, list):
            raise SyncError("the server's answer to the comparison is not understood")
        for job_key in wanted:
            if job_key in digests:
                state.records[job_key][2] = False
