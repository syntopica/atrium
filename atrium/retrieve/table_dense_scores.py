"""Score every eligible vector of the index, read from its table."""

import json
import sqlite3

import numpy as np

from atrium.embed.semantic_roles import SEMANTIC_ROLES
from atrium.retrieve.dot_scores import dot_scores
from atrium.retrieve.workspace_clause import workspace_clause
from atrium.sql.load_sql import load_sql

_BLOCK_ROWS = 4096


def table_dense_scores(
    connection: sqlite3.Connection, query: np.ndarray, workspace: str | None
) -> tuple[list[str], np.ndarray]:
    """Return the record ids in scope and their scores, in the table's order.

    The vectors are read in blocks. With every vector and text held at once, one
    call peaked at 905 MB over 136k vectors against 70 MB in blocks, and four
    calls together ended a memory server limited to 4 GB (2026-12-26).
    """
    scope, scope_parameters = workspace_clause(workspace)
    cursor = connection.execute(
        load_sql("retrieve/search_dense").format(scope=scope),
        (json.dumps(SEMANTIC_ROLES), *scope_parameters),
    )
    ids: list[str] = []
    blocks: list[np.ndarray] = []
    while rows := cursor.fetchmany(_BLOCK_ROWS):
        vectors = np.frombuffer(b"".join(row[1] for row in rows), dtype=np.float32)
        blocks.append(dot_scores(vectors.reshape(len(rows), -1), query))
        ids.extend(row[0] for row in rows)
    return ids, np.concatenate(blocks) if blocks else np.zeros(0, dtype=np.float32)
