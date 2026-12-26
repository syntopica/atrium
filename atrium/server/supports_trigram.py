"""Probe the local SQLite build without opening a server index."""

import sqlite3
from contextlib import closing

from atrium.store.schema import SCHEMA


def supports_trigram() -> bool:
    """Can this SQLite build create the real lexical tables?"""
    try:
        with closing(sqlite3.connect(":memory:")) as connection:
            connection.executescript(SCHEMA)
    except sqlite3.Error:
        return False
    return True
