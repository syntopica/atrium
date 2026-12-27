"""Leave out the pending records the server already has."""

from collections.abc import Iterator
from itertools import islice

from atrium.sync.connection import Connection
from atrium.sync.sync_state import SyncState
from atrium.sync.wanted_by_server import wanted_by_server


def lacking_records(
    connection: Connection, pending: Iterator[tuple[str, bytes]], state: SyncState
) -> Iterator[tuple[str, bytes]]:
    """Yield what the server wants of ``pending`` and settle the rest.

    A second computer holds mostly what the source has sent, and the server
    prepares no vectors while it receives records.
    """
    while batch := list(islice(pending, 200)):
        wanted = wanted_by_server(connection, {key: state.records[key][1] for key, _ in batch})
        for job_key, encoded in batch:
            if job_key in wanted:
                yield job_key, encoded
            else:
                state.records[job_key][2] = True
