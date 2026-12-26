"""Index one conversation whole, from the records the server stores."""

import sqlite3
from collections.abc import Mapping
from pathlib import Path

from atrium.erase.delete_erased_rows import delete_erased_rows
from atrium.ingest.join_output_parts import join_output_parts
from atrium.ingest.record_identity import record_identity
from atrium.ingest.rows_sha256 import rows_sha256
from atrium.ingest.supersession_rows import supersession_rows
from atrium.ingest.to_synthesis_records import to_synthesis_records
from atrium.server.choose_server_records import choose_server_records
from atrium.server.read_server_record import read_server_record
from atrium.server.read_unwanted import read_unwanted
from atrium.server.write_declarations import write_declarations
from atrium.sql.load_sql import load_sql
from atrium.store.revision import Revision
from atrium.store.upsert_revision import upsert_revision
from atrium.store.write_conversation import write_conversation
from atrium.synthesize.record_path import record_path


def index_conversation(
    data: Path,
    connection: sqlite3.Connection,
    conversation_id: str,
    job_keys: set[str],
    unwanted: tuple[frozenset[str], frozenset[str], Mapping[str, str]] | None = None,
) -> None:
    """Write the episodes of ``job_keys`` and of the keys already indexed; the caller commits."""
    forgotten, excluded, reviews = unwanted or read_unwanted(data)
    registry = data / "synthesis"
    index_id = f"synthesis/{conversation_id}"
    indexed = connection.execute(load_sql("server/conversation_job_keys"), (index_id,))
    if conversation_id in excluded:
        # An exclusion can turn into an erasure, which cannot zero what was deleted before.
        delete_erased_rows(connection, [conversation_id])
        write_declarations(connection, index_id, [])
        return
    records = []
    # Filename order, as a local ingest reads them: it settles a tie between recipes.
    for job_key in sorted(job_keys.union(row[0] for row in indexed)):
        try:
            record = read_server_record(record_path(registry, job_key))
        except OSError:
            # A rebuild promises every file named in its scan. Removals have
            # no new keys and must proceed even if an old file cannot be read.
            if job_key in job_keys:
                raise
            continue
        # An empty or forgotten record must not win over one that can be served.
        if (
            record is not None
            and record.get("conversation_id") == conversation_id
            and join_output_parts(record.get("output") or {})
            and record_identity(index_id, record["episode_id"]) not in forgotten
        ):
            records.append(record)
    chosen = list(choose_server_records(data, records, reviews).values())
    rows = [row for r in chosen for row in to_synthesis_records(r, r.get("workspace"), reviews)]
    write_conversation(connection, index_id, rows)
    if rows:
        revision = Revision(rows_sha256(rows), rows[-1].workspace, "indexed")
        upsert_revision(connection, index_id, "synthesis", revision)
    else:
        connection.execute(load_sql("store/delete_revision"), (index_id,))
    write_declarations(connection, index_id, supersession_rows(chosen, reviews))
