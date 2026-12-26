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

# With 4 threads on x86, 32 texts of 700 tokens took 2.2 GB and 20 s, and 32 of
# 2,048 tokens over 7 GB. Batches of 4 took 0.8 GB and were as fast per text
# (0.58 s) as batches of 8 or 16, so a question waits 2-3 s (2026-12-26).
_BATCH_ROWS = 4


def embed_received(data: Path, engine_lock: AbstractContextManager[object]) -> int:
    """Embed a few records at a time and return how many vectors were written.

    ``engine_lock`` is free between batches, so a search never waits for more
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
        for start in range(0, len(ids), _BATCH_ROWS):
            with hold_data_lock(data), engine_lock:
                batch = json.dumps(ids[start : start + _BATCH_ROWS])
                # Its removal may still be pending, or have failed.
                erased = [name for one in read_erased(data) for name in (one, f"synthesis/{one}")]
                found = connection.execute(
                    load_sql("server/texts_to_embed"),
                    (batch, json.dumps(SEMANTIC_ROLES), json.dumps(erased)),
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
