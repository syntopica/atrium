"""Abandon an ingest that the archive does not justify."""

import sqlite3
import sys


def refuse_ingest(connection: sqlite3.Connection, reason: str) -> int:
    """Roll back every write of this run, name the reason and return exit code 2."""
    connection.rollback()
    print(f"refused: {reason}", file=sys.stderr)
    return 2
