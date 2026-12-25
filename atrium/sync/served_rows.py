"""Which records the local index serves, without opening any."""

import sqlite3

from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forgotten_ids import forgotten_ids
from atrium.sql.load_sql import load_sql


def served_rows(
    connection: sqlite3.Connection, held_back: frozenset[str]
) -> list[tuple[str, str | None]]:
    """Return job key and project of each, read whole so no transaction stays open.

    The index decides: which recipe of an episode, and which project. The forget
    ledger is read again because a record forgotten since the last ingest is
    still indexed. Every job key in ``held_back`` is passed over.
    """
    forgotten = forgotten_ids(forget_ledger_file())
    rows = connection.execute(load_sql("sync/served_synthesis")).fetchall()
    return [
        (job_key, project)
        for record_id, job_key, project in rows
        if record_id not in forgotten and job_key not in held_back
    ]
