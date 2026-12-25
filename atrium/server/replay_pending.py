"""Finish the imports that a crash or a failure interrupted."""

from pathlib import Path

from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.index_pending import index_pending
from atrium.store.open_store import open_store


def replay_pending(data: Path) -> None:
    """Index what ``unindexed.json`` still names, taking its own turn."""
    if not (data / "unindexed.json").exists():
        return
    with hold_data_lock(data):
        connection = open_store(data / "index.sqlite3")
        try:
            index_pending(data, connection)
        finally:
            connection.close()
