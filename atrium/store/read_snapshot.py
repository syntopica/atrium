"""Pin every read of one operation to one snapshot of the index."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from atrium.sql.load_sql import load_sql


@contextmanager
def read_snapshot(connection: sqlite3.Connection) -> Iterator[None]:
    """Hold one read transaction, joining the caller's when it already has one.

    A held snapshot keeps the WAL from being reset, so it is released on every
    way out, and only by whoever opened it.
    """
    owned = not connection.in_transaction
    if owned:
        connection.execute(load_sql("context/begin_read"))
    try:
        yield
    finally:
        if owned and connection.in_transaction:
            connection.execute(load_sql("context/end_read"))
