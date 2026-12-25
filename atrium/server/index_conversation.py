"""Index one conversation whole, from the records the server stores."""

import sqlite3
from pathlib import Path

from atrium.ingest.record_identity import record_identity
from atrium.ingest.rows_sha256 import rows_sha256
from atrium.ingest.supersession_rows import supersession_rows
from atrium.ingest.to_synthesis_records import to_synthesis_records
from atrium.ledger.read_record_file import read_record_file
from atrium.server.read_unwanted import read_unwanted
from atrium.sql.load_sql import load_sql
from atrium.store.revision import Revision
from atrium.store.upsert_revision import upsert_revision
from atrium.store.write_conversation import write_conversation
from atrium.synthesize.choose_served_records import choose_served_records
from atrium.synthesize.read_recipe_priority import read_recipe_priority
from atrium.synthesize.record_path import record_path


def index_conversation(
    data: Path,
    connection: sqlite3.Connection,
    conversation_id: str,
    job_keys: set[str],
    unwanted: tuple[frozenset[str], frozenset[str]] | None = None,
) -> None:
    """Write the episodes of ``job_keys`` and of the keys already indexed; the caller commits."""
    forgotten, excluded = unwanted or read_unwanted(data)
    registry = data / "synthesis"
    index_id = f"synthesis/{conversation_id}"
    indexed = connection.execute(load_sql("server/conversation_job_keys"), (index_id,))
    records = []
    if conversation_id not in excluded:
        # Filename order, as a local ingest reads them: it settles a tie between recipes.
        for job_key in sorted(job_keys.union(row[0] for row in indexed)):
            record = read_record_file(record_path(registry, job_key))
            if record is not None and record.get("conversation_id") == conversation_id:
                records.append(record)
    chosen = [
        record
        for record in choose_served_records(records, read_recipe_priority(registry)).values()
        if record_identity(index_id, record["episode_id"]) not in forgotten
    ]
    rows = [row for r in chosen for row in to_synthesis_records(r, r.get("workspace"))]
    connection.execute(load_sql("server/delete_conversation_supersessions"), (index_id,))
    write_conversation(connection, index_id, rows)
    if rows:
        revision = Revision(rows_sha256(rows), rows[-1].workspace, "indexed")
        upsert_revision(connection, index_id, "synthesis", revision)
    else:
        connection.execute(load_sql("store/delete_revision"), (index_id,))
    connection.executemany(load_sql("store/insert_supersession"), supersession_rows(chosen))
