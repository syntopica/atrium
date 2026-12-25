"""The index a sync pass reads."""

import sqlite3
from pathlib import Path

from atrium.store.open_store import open_store
from atrium.sync.sync_error import SyncError


def open_served_index(index: Path) -> sqlite3.Connection:
    """Return a read-only connection; a sync never creates an index.

    Raises:
        SyncError: there is no index to read.
    """
    try:
        return open_store(index, read_only=True)
    except (OSError, sqlite3.Error):
        raise SyncError("no readable index: run `atrium ingest` first") from None
