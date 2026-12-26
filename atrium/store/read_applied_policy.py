"""The policy digest the last full ingest recorded."""

import sqlite3

from atrium.sql.load_sql import load_sql


def read_applied_policy(connection: sqlite3.Connection) -> str | None:
    """Return the digest, or None when no full ingest recorded one."""
    row = connection.execute(load_sql("store/read_applied_policy")).fetchone()
    return None if row is None else str(row[0])
