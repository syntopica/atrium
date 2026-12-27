"""Rank in memory, then read only the winning records from the index."""

import json
import sqlite3
import time

import numpy as np

from atrium.context.context_scope import context_scope
from atrium.context.dense_matrix import DenseMatrix
from atrium.context.dense_matrix_scope import dense_matrix_scope
from atrium.embed.semantic_roles import SEMANTIC_ROLES
from atrium.retrieve.hit import Hit
from atrium.sql.load_sql import load_sql


def dense_matrix_hits(  # noqa: PLR0913 -- same contract as dense_hits plus the matrix
    connection: sqlite3.Connection,
    matrix: DenseMatrix,
    vector: np.ndarray,
    limit: int,
    *,
    curated: bool,
    workspace: str | None = None,
    warnings: set[str] | None = None,
    deadline: float | None = None,
) -> list[Hit]:
    """Return what dense_hits returns, touching the index for ``limit`` rows only.

    A matrix older than the index can name records that have since gone or
    changed. A hit is returned only while the live row is in scope and holds the
    very vector that was ranked; others add ``dense_hits_stale_dropped`` to
    ``warnings`` and the next candidates are read instead, until ``deadline``.
    A record with
    several rows (an episode and each of its facts) is returned once, at its
    best row's score.
    """
    rows = np.flatnonzero(dense_matrix_scope(matrix, curated=curated, workspace=workspace))
    if not len(rows):
        return []
    # Every row is scored, in scope or not: copying the rows in scope first took
    # 1.2 to 3 s a question on the memory server, scoring them all takes 10 ms.
    scores = matrix.vectors @ np.asarray(vector, dtype=np.float32)
    if not np.isfinite(scores[rows]).all():
        raise ValueError("invalid context vector scores")
    order = rows[np.argsort(-scores[rows], kind="stable")]
    hits: list[Hit] = []
    returned: set[str] = set()
    scope, parameters = context_scope(curated, workspace)
    roles = json.dumps(SEMANTIC_ROLES)
    for start in range(0, len(order), max(limit * 2, 16)):
        if deadline is not None and time.monotonic() >= deadline:
            break
        batch = order[start : start + max(limit * 2, 16)]
        ids = [str(matrix.ids[i]) for i in batch]
        found = {
            row[0]: row
            for row in connection.execute(
                load_sql("context/records_by_ids").format(
                    placeholders=",".join("?" * len(ids)), scope=scope
                ),
                (*ids, roles, *parameters),
            )
        }
        for position, record_id in zip(batch.tolist(), ids, strict=True):
            row = found.get(record_id)
            if record_id in returned:
                continue
            if row is None or row[7] != matrix.vectors[position].tobytes():
                if warnings is not None:
                    warnings.add("dense_hits_stale_dropped")
                continue
            returned.add(record_id)
            hits.append(
                Hit(
                    row[0],
                    row[1],
                    float(scores[position]),
                    "dense",
                    row[2],
                    row[3],
                    row[4],
                    row[5],
                    row[6],
                )
            )
            if len(hits) == limit:
                return hits
    return hits
