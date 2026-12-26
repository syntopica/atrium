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
    """Store one float32 vector per (record_id, embedded text), skipping stale ones.

    The insert is guarded by the very text that was embedded: inference takes
    seconds, and a reconciliation landing in between would otherwise leave a
    vector of superseded text on the new row. The revision hash does not tell
    them apart, since text can change under it. A skipped row stays unembedded
    for the next embed run. The role is guarded the same way: a review can
    change it too, and an ineligible role never holds a vector.

    The caller owns the transaction, exactly as with records.
    """
    if len(rows) != len(matrix):
        raise ValueError("rows and matrix must correspond one to one")
    written = 0
    roles = json.dumps(SEMANTIC_ROLES)
    for (record_id, text), vector in zip(rows, matrix, strict=True):
        cursor = connection.execute(
            load_sql("store/insert_vector_guarded"),
            (np.asarray(vector, dtype=np.float32).tobytes(), record_id, text, roles),
        )
        written += cursor.rowcount
    return written
