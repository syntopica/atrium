"""Read which vectors an index holds, tolerating one that predates the counter."""

import sqlite3

from atrium.sql.load_sql import load_sql


def read_dense_generation(connection: sqlite3.Connection) -> tuple[int, str] | None:
    """Return (counter, database token), or None when no writer has installed the counter.

    The token is empty on an index no writer has opened since it was added.
    """
    try:
        row = connection.execute(load_sql("context/dense_generation")).fetchone()
    except sqlite3.OperationalError:
        return None
    if row is None:
        return None
    try:
        identity = connection.execute(load_sql("context/dense_identity")).fetchone()
    except sqlite3.OperationalError:
        identity = None
    return int(row[0]), "" if identity is None else str(identity[0])
