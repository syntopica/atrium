"""Keep one immutable set of retirement decisions per resident engine."""

import sqlite3
from threading import Lock

from atrium.context.read_retirements import read_retirements
from atrium.context.retirement import Retirement
from atrium.sql.load_sql import load_sql


class RetirementCache:
    """A fresh index has its own token even if it has exactly as many note writes."""

    def __init__(self) -> None:
        """Keep no connection between calls."""
        self._entry: tuple[bytes, tuple[Retirement, ...]] | None = None
        self._lock = Lock()

    def read(self, connection: sqlite3.Connection) -> list[Retirement]:
        """Read the generation and notes at one snapshot; legacy indexes bypass caching."""
        if connection.in_transaction:
            return read_retirements(connection)
        with self._lock:
            connection.execute(load_sql("context/begin_read"))
            try:
                try:
                    row = connection.execute(load_sql("context/note_generation")).fetchone()
                except sqlite3.OperationalError as error:
                    if "no such table: note_generation" not in str(error):
                        raise
                    row = None
                if row is None:
                    return read_retirements(connection)
                if self._entry is None or self._entry[0] != row[0]:
                    self._entry = row[0], tuple(read_retirements(connection))
                return list(self._entry[1])
            finally:
                connection.execute(load_sql("context/end_read"))
