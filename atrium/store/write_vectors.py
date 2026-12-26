"""Persist embedding vectors for records."""

import json
import sqlite3

import numpy as np

from atrium.embed.semantic_roles import SEMANTIC_ROLES
from atrium.sql.load_sql import load_sql


def write_vectors(
    connection: sqlite3.Connection,
    rows: list[tuple[str, str]],
    matrix: np.ndarray,
) -> int:
    """Store one float32 vector per (record_id, source_sha256), skipping stale ones.

    The insert is guarded by the revision hash the text was read at: embedding
    takes seconds, and a reconciliation landing in between would otherwise leave
    a vector computed from superseded text attached to the new revision --
    indistinguishable from a healthy vector once stored. A skipped row simply
    stays unembedded and the next embed run picks up its current revision. The
    role is guarded the same way: a review can change it without changing the
    hash, and an ineligible role never holds a vector.

    The caller owns the transaction, exactly as with records.
    """
    if len(rows) != len(matrix):
        raise ValueError("rows and matrix must correspond one to one")
    written = 0
    roles = json.dumps(SEMANTIC_ROLES)
    for (record_id, source_sha256), vector in zip(rows, matrix, strict=True):
        cursor = connection.execute(
            load_sql("store/insert_vector_guarded"),
            (np.asarray(vector, dtype=np.float32).tobytes(), record_id, source_sha256, roles),
        )
        written += cursor.rowcount
    return written
