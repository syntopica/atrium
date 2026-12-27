"""Give a vector to the received records that lack one."""

import json
from contextlib import AbstractContextManager
from pathlib import Path

from atrium.embed.embedder import Embedder
from atrium.embed.semantic_roles import SEMANTIC_ROLES
from atrium.erase.read_erased import read_erased
from atrium.server.hold_data_lock import hold_data_lock
from atrium.sql.load_sql import load_sql
from atrium.store.open_store import open_store
from atrium.store.write_vectors import write_vectors


def embed_received(data: Path, engine_lock: AbstractContextManager[object]) -> int:
    """Embed the records one at a time and return how many vectors were written.

    ``engine_lock`` is free between records, so a search never waits for more
    than one. The index lock is held with it: a text cannot change between its
    reading and the writing of its vector.
    """
    if not (data / "index.sqlite3").exists():
        return 0
    connection = open_store(data / "index.sqlite3")
    try:
        ids = [
            row[0]
            for row in connection.execute(
                load_sql("server/pending_vector_ids"), (json.dumps(SEMANTIC_ROLES),)
            )
        ]
        if not ids:
            return 0
        embedder = Embedder(batch=True)
        written = 0
        # One text at a time: a batch saves no time on x86 and a question waits for all of
        # it. 48 texts with 4 cores took 30-34 s one by one and 35-37 s in batches of 4,
        # but the longest batch lasted 8.9 s and the longest text 2 s (2026-12-27).
        for record_id in ids:
            with hold_data_lock(data), engine_lock:
                wanted = json.dumps([record_id])
                # Its removal may still be pending, or have failed.
                erased = [name for one in read_erased(data) for name in (one, f"synthesis/{one}")]
                found = connection.execute(
                    load_sql("server/texts_to_embed"),
                    (wanted, json.dumps(SEMANTIC_ROLES), json.dumps(erased)),
                ).fetchall()
                if not found:
                    continue
                matrix = embedder.embed([text for _, _, text in found])
                with connection:
                    written += write_vectors(
                        connection, [(rid, text) for rid, _, text in found], matrix
                    )
        return written
    finally:
        connection.close()
