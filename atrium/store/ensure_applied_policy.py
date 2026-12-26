"""Create the table recording which policy the last full ingest applied."""

import sqlite3

from atrium.sql.load_sql import load_sql


def ensure_applied_policy(connection: sqlite3.Connection) -> None:
    """Add the applied-policy table to an index that lacks it."""
    connection.execute(load_sql("store/create_applied_policy"))
