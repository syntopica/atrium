"""The generation of the vectors the index holds now."""

import sqlite3
from pathlib import Path

from atrium.context.read_dense_generation import read_dense_generation
from atrium.store.open_store import open_store


def live_dense_generation(index: Path) -> tuple[int, str] | None:
    """Return the counter and database token of ``index``, or None when it cannot be read."""
    try:
        connection = open_store(index, read_only=True)
        try:
            return read_dense_generation(connection)
        finally:
            connection.close()
    except (OSError, sqlite3.Error, RuntimeError):
        return None
