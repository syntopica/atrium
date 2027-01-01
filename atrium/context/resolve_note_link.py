"""Resolve the first indexed candidate in the originating provider."""

import sqlite3
from typing import Any

from atrium.sql.load_sql import load_sql


def resolve_note_link(
    db: sqlite3.Connection, provider: str, candidates: tuple[str, ...], limit: int
) -> list[tuple[Any, ...]]:
    """Apply identical path precedence in forward and reverse navigation."""
    for candidate in candidates:
        rows = db.execute(load_sql("context/linked_notes"), (provider, candidate, limit)).fetchall()
        if rows:
            return rows
    return []
