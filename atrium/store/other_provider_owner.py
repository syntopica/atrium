"""Who else holds a conversation id."""

import sqlite3

from atrium.sql.load_sql import load_sql


def other_provider_owner(
    connection: sqlite3.Connection, conversation_id: str, provider: str
) -> str | None:
    """Return a provider other than ``provider`` holding rows or a revision."""
    row = connection.execute(
        load_sql("store/other_provider_owner"),
        {"conversation_id": conversation_id, "provider": provider},
    ).fetchone()
    return row[0] if row else None
