"""Resolve a citation in the current snapshot."""

import sqlite3

from atrium.feedback.valid_revision import valid_revision
from atrium.retrieve.hit import Hit
from atrium.sql.load_sql import load_sql


def pinned_record(db: sqlite3.Connection, key: str, revision: str) -> tuple[Hit, str | None]:
    """Reject missing records and changed revisions."""
    if not isinstance(key, str) or not valid_revision(revision):
        raise ValueError
    row = db.execute(load_sql("context/pinned_record"), (key, revision)).fetchone()
    if not row:
        raise ValueError
    return Hit(row[0], row[1], 0.0, "local", *row[2:7]), row[7]
