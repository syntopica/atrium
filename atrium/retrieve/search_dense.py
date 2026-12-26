"""Dense semantic retrieval -- the lane that works when no word overlaps."""

import json
import sqlite3

import numpy as np

from atrium.embed.semantic_roles import SEMANTIC_ROLES
from atrium.retrieve.hit import Hit
from atrium.retrieve.workspace_clause import workspace_clause
from atrium.sql.load_sql import load_sql
from atrium.store.read_snapshot import read_snapshot

_BLOCK_ROWS = 4096


def search_dense(
    connection: sqlite3.Connection,
    query_vector: np.ndarray,
    limit: int = 20,
    workspace: str | None = None,
) -> list[Hit]:
    """Return the records whose vectors are nearest to ``query_vector``.

    Exact cosine over every eligible stored vector, deliberately: an approximate
    index would reintroduce the corruption class the previous system paid for
    (HNSW compaction failures, index divergence).

    The vectors are read in blocks, and only the winners bring their text. With
    every vector and text held at once, one call peaked at 905 MB over 136k
    vectors against 70 MB in blocks, and four calls together ended a memory
    server limited to 4 GB (2026-12-26).
    """
    scope, scope_parameters = workspace_clause(workspace)
    roles = json.dumps(SEMANTIC_ROLES)
    query = np.asarray(query_vector, dtype=np.float32)
    ids: list[str] = []
    blocks: list[np.ndarray] = []
    with read_snapshot(connection):
        cursor = connection.execute(
            load_sql("retrieve/search_dense").format(scope=scope), (roles, *scope_parameters)
        )
        while rows := cursor.fetchmany(_BLOCK_ROWS):
            vectors = np.frombuffer(b"".join(row[1] for row in rows), dtype=np.float32)
            blocks.append(vectors.reshape(len(rows), -1) @ query)
            ids.extend(row[0] for row in rows)
        if not ids:
            return []
        scores = np.concatenate(blocks)
        # Ties break on record_id, never on physical row order: a fresh build and
        # a reconciled build store identical rows in different order, and
        # equal-score results must still rank identically on every machine.
        order = np.lexsort((np.asarray(ids), -scores))[:limit]
        winner = load_sql("context/records_by_ids").format(placeholders="?", scope="")
        found = [connection.execute(winner, (ids[i], roles)).fetchone() for i in order]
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
