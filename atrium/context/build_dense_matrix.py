"""Copy every embedded vector out of the index in one consistent snapshot."""

import sqlite3

import numpy as np

from atrium.context.dense_matrix import DenseMatrix
from atrium.context.read_dense_generation import read_dense_generation
from atrium.embed.semantic_roles import SEMANTIC_ROLES
from atrium.sql.load_sql import load_sql
from atrium.store.read_snapshot import read_snapshot

_CHUNK_ROWS = 512


def build_dense_matrix(connection: sqlite3.Connection) -> DenseMatrix:
    """Read the counter and the rows inside one read transaction.

    Under WAL a read transaction sees one snapshot, so the generation stamped on
    the matrix is exactly the one its rows came from, even while a refresh
    writes. Text is never copied: ranking needs ids and vectors, and the few
    winners are fetched from the index afterwards.

    The vectors go straight into one array. Holding every row at once took
    several times its size, and a server that rebuilds during an upload did not
    give that memory back (2026-12-29).
    """
    placeholders = ",".join("?" * len(SEMANTIC_ROLES))
    ids: list[str] = []
    roles: list[str] = []
    workspaces: list[str] = []
    vectors = np.zeros((0, 0), dtype=np.float32)
    with read_snapshot(connection):
        generation = read_dense_generation(connection)
        total = connection.execute(
            load_sql("context/count_dense_matrix_rows").format(placeholders=placeholders),
            SEMANTIC_ROLES,
        ).fetchone()[0]
        cursor = connection.execute(
            load_sql("context/dense_matrix_rows").format(placeholders=placeholders),
            SEMANTIC_ROLES,
        )
        while rows := cursor.fetchmany(_CHUNK_ROWS):
            start = len(ids)
            if not start:
                vectors = np.empty((total, len(rows[0][3]) // 4), dtype=np.float32)
            if any(len(row[3]) != vectors.shape[1] * 4 for row in rows):
                raise ValueError("the index holds vectors of different sizes")
            chunk = vectors[start : start + len(rows)]
            chunk[:] = np.frombuffer(b"".join(row[3] for row in rows), np.float32).reshape(
                chunk.shape
            )
            if not np.isfinite(chunk).all():
                raise ValueError("the index holds a non-finite vector")
            ids += [row[0] for row in rows]
            roles += [row[1] for row in rows]
            workspaces += [row[2] or "" for row in rows]
    if len(ids) != total:
        raise ValueError("the index returned fewer vectors than it counted")
    return DenseMatrix(
        generation,
        np.array(ids, dtype=str),
        np.array(roles, dtype=str),
        np.array(workspaces, dtype=str),
        vectors,
    )
