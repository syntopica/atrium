"""The index a sync pass reads."""

import sqlite3
from pathlib import Path

from atrium.store.erasure_unfinished_error import ErasureUnfinishedError
from atrium.store.open_admitted_store import open_admitted_store
from atrium.sync.sync_error import SyncError


def open_served_index(index: Path) -> sqlite3.Connection:
    """Return a read-only connection; a sync never creates an index.

    Raises:
        SyncError: there is no index to read.
    """
    try:
        return open_admitted_store(index)
    except ErasureUnfinishedError as error:
        raise SyncError(str(error)) from None
    except (OSError, sqlite3.Error):
        raise SyncError("no readable index: run `atrium ingest` first") from None
