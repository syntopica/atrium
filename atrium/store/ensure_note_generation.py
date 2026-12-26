"""Install the retirement cache's invalidation signal on a writable index."""

import sqlite3

from atrium.sql.load_sql import load_sql


def ensure_note_generation(connection: sqlite3.Connection) -> None:
    """Refresh a unique token when notes change, including in an independent rebuild."""
    connection.execute(load_sql("store/create_note_generation"))
    connection.execute(load_sql("store/seed_note_generation"))
    connection.execute(load_sql("store/create_note_generation_insert_trigger"))
    connection.execute(load_sql("store/create_note_generation_delete_trigger"))
    connection.execute(load_sql("store/create_note_generation_update_trigger"))
