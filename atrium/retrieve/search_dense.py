"""Dense semantic retrieval -- the lane that works when no word overlaps."""

import json
import sqlite3

import numpy as np

from atrium.context.dense_matrix import DenseMatrix
from atrium.context.read_dense_generation import read_dense_generation
from atrium.embed.semantic_roles import SEMANTIC_ROLES
from atrium.retrieve.hit import Hit
from atrium.retrieve.matrix_dense_scores import matrix_dense_scores
from atrium.retrieve.table_dense_scores import table_dense_scores
from atrium.sql.load_sql import load_sql
from atrium.store.read_snapshot import read_snapshot


def search_dense(
    connection: sqlite3.Connection,
    query_vector: np.ndarray,
    limit: int = 20,
    workspace: str | None = None,
    matrix: DenseMatrix | None = None,
) -> list[Hit]:
    """Return the records whose vectors are nearest to ``query_vector``.

    Exact cosine over every eligible stored vector, deliberately: an approximate
    index would reintroduce the corruption class the previous system paid for
    (HNSW compaction failures, index divergence).

    Only the winners bring their text. ``matrix`` ranks a resident copy of the
    vectors instead of reading the table, and only while its generation is the
    one of this snapshot; a stale one leaves the table to answer.
    """
    roles = json.dumps(SEMANTIC_ROLES)
    query = np.asarray(query_vector, dtype=np.float32)
    ids: list[str] | np.ndarray
    with read_snapshot(connection):
        # The matrix stores a missing workspace as "", which only the table tells apart.
        if (
            matrix is not None
            and workspace != ""
            and matrix.generation is not None
            and matrix.generation == read_dense_generation(connection)
        ):
            ids, scores = matrix_dense_scores(matrix, query, workspace)
        else:
            ids, scores = table_dense_scores(connection, query, workspace)
        if not len(ids):
            return []
        # Ties break on record_id, never on physical row order: a fresh build and
        # a reconciled build store identical rows in different order, and
        # equal-score results must still rank identically on every machine.
        order = np.lexsort((np.asarray(ids), -scores))[:limit]
        winner = load_sql("context/records_by_ids").format(placeholders="?", scope="")
        found = [connection.execute(winner, (str(ids[i]), roles)).fetchone() for i in order]
    return [
        Hit(
            record_id=row[0],
            text=row[1],
            score=float(scores[i]),
            lane="dense",
            conversation_id=row[2],
            source_sha256=row[3],
            authored_at=row[4],
            provider=row[5],
            role=row[6],
        )
        for i, row in zip(order, found, strict=True)
    ]
