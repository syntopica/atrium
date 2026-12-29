"""Hosted search ranks the resident matrix in exactly the order of the vectors table."""

import json

import numpy as np
import pytest
from engine_server import EngineServer, filled
from fake_models import install_fake_models, word_vectors

from atrium.context.build_dense_matrix import build_dense_matrix
from atrium.record import Record
from atrium.retrieve.search_dense import search_dense
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation
from atrium.store.write_vectors import write_vectors

_PROJECT = "/work/server_a"
_DIMENSIONS = 384
_TABLE = "atrium.retrieve.search_dense.table_dense_scores"


def _record(record_id, role, workspace):
    return Record(
        record_id,
        record_id,
        record_id,
        "s",
        "fixture",
        role,
        f"text of {record_id}",
        "2026-10-10T00:00:00Z",
        workspace,
        None,
        0,
    )


def _add(connection, layout, vectors):
    with connection:
        for record_id, role, workspace in layout:
            write_conversation(connection, record_id, [_record(record_id, role, workspace)])
        write_vectors(connection, [(row[0], f"text of {row[0]}") for row in layout], vectors)


@pytest.fixture
def query():
    return np.random.default_rng(5).standard_normal(_DIMENSIONS).astype(np.float32)


@pytest.fixture
def store(tmp_path, query):
    layout = [
        ("note-null", "note", None),
        ("note-inside", "note", _PROJECT),
        ("source-inside", "source", _PROJECT),
        ("unreviewed-inside", "unreviewed", _PROJECT),
        ("syn-root", "synthesis", _PROJECT),
        ("syn-child", "synthesis", _PROJECT + "/sub"),
        ("syn-sibling", "synthesis", _PROJECT + "-other"),
        ("syn-wildcard", "synthesis", "/work/serverXa"),
        ("syn-slash", "synthesis", "/work/slash/"),
    ] + [(f"tie-{n:04}", "synthesis", _PROJECT if n % 3 else "/other") for n in range(4300)]
    rng = np.random.default_rng(11)
    vectors = rng.standard_normal((len(layout), _DIMENSIONS)).astype(np.float32)
    # One vector many times over, inserted against the id order.
    vectors[9:] = query + vectors[0]
    layout[9:] = layout[9:][::-1]
    connection = open_store(tmp_path / "index.sqlite3")
    _add(connection, layout, vectors)
    yield connection
    connection.close()


def _refuse(*arguments):
    raise AssertionError("the vectors table was scanned")


@pytest.mark.parametrize("limit", [1, 7, 60, 10_000])
@pytest.mark.parametrize(
    "workspace",
    [None, _PROJECT, _PROJECT + "/sub", "/work/slash/", "/work/slash", "/work/nothing"],
)
def test_the_matrix_returns_the_hits_of_the_table(store, query, monkeypatch, workspace, limit):
    expected = search_dense(store, query, limit, workspace)
    matrix = build_dense_matrix(store)
    monkeypatch.setattr(_TABLE, _refuse)
    assert search_dense(store, query, limit, workspace, matrix) == expected


def test_equal_vectors_rank_by_record_id(store, query):
    ids = [hit.record_id for hit in search_dense(store, query, 10_000) if "tie-" in hit.record_id]
    assert ids == sorted(ids)
    assert len(ids) == 4300


def test_a_stale_matrix_leaves_the_table_to_answer(store, query):
    matrix = build_dense_matrix(store)
    _add(store, [("syn-new", "synthesis", _PROJECT)], query[None])
    with store:
        write_conversation(store, "tie-0001", [])
    hits = search_dense(store, query, 10_000, _PROJECT, matrix)
    found = [hit.record_id for hit in hits]
    assert "syn-new" in found
    assert "tie-0001" not in found


def test_the_hosted_tool_ranks_the_resident_matrix(tmp_path, monkeypatch):
    install_fake_models(monkeypatch)
    server = EngineServer(filled(tmp_path / "data"))
    try:
        monkeypatch.setattr(_TABLE, _refuse)
        for project in (None, "demo"):
            failed, text, found = server.call("search", query="what is beta", project=project)
            assert not failed, text
            # A broken dense lane falls back to words, so the lane is what proves it ran.
            assert "fused" in {item["lane"] for item in found["result"]}
    finally:
        server.stop()


def test_the_hosted_tool_finds_what_arrived_after_its_matrix(tmp_path, monkeypatch):
    install_fake_models(monkeypatch)
    data = filled(tmp_path / "data")
    server = EngineServer(data)
    try:
        failed, text, _ = server.call("search", query="what is beta")
        assert not failed, text
        # The background embedding is left out: the vector is there, the matrix is not told.
        connection = open_store(data / "index.sqlite3")
        _add(
            connection,
            [("syn-late", "synthesis", _PROJECT)],
            word_vectors(["what is beta"]),
        )
        connection.close()
        failed, text, found = server.call("search", query="what is beta")
        assert not failed, text
        assert "text of syn-late" in json.dumps(found)
    finally:
        server.stop()
