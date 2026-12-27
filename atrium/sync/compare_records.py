"""Ask the server which of the known digests it lacks."""

from atrium.sync.connection import Connection
from atrium.sync.sync_state import SyncState
from atrium.sync.wanted_by_server import wanted_by_server


def compare_records(connection: Connection, state: SyncState) -> None:
    """Unsettle every record the server wants, so this pass sends it."""
    known = [(job_key, entry[1]) for job_key, entry in state.records.items() if entry[1]]
    for start in range(0, len(known), 5000):
        for job_key in wanted_by_server(connection, dict(known[start : start + 5000])):
            state.records[job_key][2] = False
