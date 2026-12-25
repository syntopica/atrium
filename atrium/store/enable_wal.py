"""Switch a connection's database to write-ahead logging."""

import sqlite3
import time


def enable_wal(connection: sqlite3.Connection) -> None:
    """Set WAL, waiting out another first open of the same new index.

    SQLite does not call the busy handler for this switch, so ``busy_timeout``
    does not cover it. A database already in WAL answers at once.
    """
    deadline = time.monotonic() + 30
    while True:
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            return
        except sqlite3.OperationalError as error:
            if error.sqlite_errorcode != sqlite3.SQLITE_BUSY or time.monotonic() > deadline:
                raise
            time.sleep(0.01)
