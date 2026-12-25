"""Replace what one conversation declares superseded, and the marks it decides."""

import sqlite3

from atrium.sql.load_sql import load_sql


def write_declarations(
    connection: sqlite3.Connection,
    conversation_id: str,
    rows: list[tuple[str, str, str | None]],
) -> None:
    """Keep ``rows`` as the declarations of ``conversation_id``; the caller commits."""
    connection.execute(load_sql("server/create_declarations"))
    connection.execute(load_sql("server/create_declarations_conversation_index"))
    connection.execute(load_sql("server/create_declarations_record_index"))
    old = connection.execute(load_sql("server/declared_targets"), (conversation_id,)).fetchall()
    connection.execute(load_sql("server/delete_declarations"), (conversation_id,))
    connection.executemany(
        load_sql("server/insert_declaration"), [(conversation_id, *row) for row in rows]
    )
    targets = [(target,) for target in {row[0] for row in (*old, *rows)}]
    connection.executemany(load_sql("server/delete_mark"), targets)
    connection.executemany(load_sql("server/restore_mark"), targets)
