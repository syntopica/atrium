"""A dense hit is served only while its live row still matches the ranked vector."""

import sqlite3
from contextlib import closing

import numpy as np
import pytest

from atrium.context.build_dense_matrix import build_dense_matrix
from atrium.context.dense_matrix import DenseMatrix
from atrium.context.dense_matrix_hits import dense_matrix_hits
from atrium.context.load_dense_matrix import load_dense_matrix
from atrium.context.read_dense_generation import read_dense_generation
from atrium.context.save_dense_matrix import save_dense_matrix
from atrium.record import Record
from atrium.serve.dense_matrix_holder import DenseMatrixHolder
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation
from atrium.store.write_vectors import write_vectors

_PROJECT = "/work/server-a"
_QUERY = np.array([1.0, 0.0], dtype=np.float32)


def _record(text="first text", role="synthesis", workspace=_PROJECT):
    return Record(
        "r", "r", "c", "sha-" + text, "fixture", role, text, "2026-10-10", workspace, None, 0
    )


def _put(connection, record, vector):
    with connection:
        write_conversation(connection, "c", [record])
        write_vectors(connection, [("r", record.source_sha256)], np.array([vector], np.float32))


def _hits(connection, matrix):
    return dense_matrix_hits(connection, matrix, _QUERY, 5, curated=False, workspace=_PROJECT)


@pytest.mark.parametrize(
    ("changed", "vector"),
    [
        (_record(text="other text"), [0.0, 1.0]),
        (_record(role="unreviewed"), [1.0, 0.0]),
        (_record(role="user"), [1.0, 0.0]),
        (_record(workspace="/work/server-b"), [1.0, 0.0]),
    ],
    ids=["id reused for other text", "role unreviewed", "role user", "workspace moved"],
)
def test_a_stale_matrix_hit_is_dropped(tmp_path, changed, vector):
    index = tmp_path / "index.sqlite3"
    with closing(open_store(index)) as writer:
        _put(writer, _record(), [1.0, 0.0])
        with closing(open_store(index, read_only=True)) as reader:
            matrix = build_dense_matrix(reader)
            assert [hit.text for hit in _hits(reader, matrix)] == ["first text"]
            _put(writer, changed, vector)
            assert _hits(reader, matrix) == []


def test_another_database_with_the_same_counter_is_stale(tmp_path):
    for name, text in (("live", "first text"), ("other", "other text")):
        with closing(open_store(tmp_path / name)) as connection:
            _put(connection, _record(text=text), [1.0, 0.0])
    holder = DenseMatrixHolder(tmp_path / "live", tmp_path / "dense-matrix.npz")
    holder.prepare()
    with (
        closing(sqlite3.connect(tmp_path / "other")) as other,
        closing(sqlite3.connect(tmp_path / "live")) as live,
    ):
        other.backup(live)
    with closing(open_store(tmp_path / "live", read_only=True)) as reader:
        current = read_dense_generation(reader)
        assert current[0] == holder.matrix.generation[0]
        _, warnings = holder.current(current)
    assert warnings == ["dense_matrix_stale_rebuilding"]


@pytest.mark.parametrize(
    "changes",
    [
        {"vectors": np.zeros(2, np.float32)},
        {"vectors": np.zeros((1, 2), np.float64)},
        {"ids": np.array([["r"]])},
        {"roles": np.array([1])},
    ],
    ids=["one dimension", "float64", "two dimensional ids", "numeric roles"],
)
def test_a_saved_matrix_of_the_wrong_shape_is_refused(tmp_path, changes):
    fields = {
        "ids": np.array(["r"]),
        "roles": np.array(["synthesis"]),
        "workspaces": np.array([""]),
        "vectors": np.zeros((1, 2), np.float32),
    } | changes
    save_dense_matrix(DenseMatrix((1, "t"), **fields), tmp_path / "m.npz")
    assert load_dense_matrix(tmp_path / "m.npz") is None
