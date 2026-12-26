"""Truncate the write-ahead log once for each erasure the server applied."""

import json
import sqlite3
from pathlib import Path

from atrium.server.publish_bytes_atomically import publish_bytes_atomically
from atrium.sql.load_sql import load_sql


def truncate_erased_log(
    data: Path, connection: sqlite3.Connection, erased: frozenset[str], present: set[str]
) -> bool:
    """Return ``False`` when a reader kept the log, so the removals must run again.

    Truncation is owed for each id of ``erased`` not noted yet, and again when
    one of them had rows in the index (``present``), as after a restored copy.
    """
    noted_file = data / "truncated-erasures.json"
    noted = set(json.loads(noted_file.read_bytes())) if noted_file.exists() else set()
    owed = (erased - noted) | (erased & present)
    if not owed:
        return True
    busy = connection.execute(load_sql("store/wal_checkpoint_truncate")).fetchone()[0]
    done = noted - owed if busy else noted | erased
    publish_bytes_atomically(data, noted_file, json.dumps(sorted(done)).encode())
    return not busy
