"""Record the policy a full ingest applied."""

import sqlite3

from atrium.sql.load_sql import load_sql


def write_applied_policy(connection: sqlite3.Connection, policy_sha256: str) -> None:
    """Keep ``policy_sha256`` in the caller's transaction."""
    connection.execute(load_sql("store/write_applied_policy"), {"policy_sha256": policy_sha256})
