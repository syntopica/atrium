"""Role eligibility is checked before inference, storage, carry-over and retrieval."""

from contextlib import closing, contextmanager

import numpy as np
import pytest
from load_test_sql import load_test_sql

from atrium.record import Record
from atrium.retrieve.search_dense import search_dense
from atrium.server.carry_vectors import carry_vectors
from atrium.server.embed_received import embed_received
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation
from atrium.store.write_vectors import write_vectors

_VECTOR = np.array([[1.0, 0.0]], dtype=np.float32)


def _record(role):
    return Record("r", "r", "c", "sha", "fixture", role, "same text", None, None, None, 0)


def _write(connection, role):
    with connection:
        write_conversation(connection, "c", [_record(role)])


def _count(connection):
    return connection.execute(load_test_sql("count_vectors")).fetchone()[0]


@pytest.mark.parametrize("role", ["source", "unreviewed", "user"])
def test_an_ineligible_role_gets_no_vector(tmp_path, role):
    with closing(open_store(tmp_path / "index.sqlite3")) as connection:
        _write(connection, role)
        with connection:
            assert write_vectors(connection, [("r", "same text")], _VECTOR) == 0


def test_carry_over_skips_a_record_whose_role_became_ineligible(tmp_path):
    with closing(open_store(tmp_path / "old")) as old:
        _write(old, "synthesis")
        with old:
            write_vectors(old, [("r", "same text")], _VECTOR)
    with closing(open_store(tmp_path / "new")) as new:
        _write(new, "unreviewed")
        carry_vectors(new, tmp_path / "old")
        assert _count(new) == 0


def test_a_role_withdrawn_before_the_batch_is_not_inferred(tmp_path, monkeypatch):
    embedded = []

    class _Embedder:
        def __init__(self, batch):
            pass

        def embed(self, texts):
            embedded.extend(texts)
            return np.repeat(_VECTOR, len(texts), axis=0)

    index = tmp_path / "index.sqlite3"
    with closing(open_store(index)) as connection:
        _write(connection, "synthesis")

    @contextmanager
    def turn():
        with closing(open_store(index)) as other:
            _write(other, "unreviewed")
        yield

    monkeypatch.setattr("atrium.server.embed_received.Embedder", _Embedder)
    assert embed_received(tmp_path, turn()) == 0
    assert embedded == []


def test_a_leftover_vector_of_an_ineligible_role_is_not_retrieved(tmp_path):
    with closing(open_store(tmp_path / "index.sqlite3")) as connection:
        _write(connection, "source")
        with connection:
            connection.execute(load_test_sql("insert_vector"), ("r", _VECTOR.tobytes()))
        assert search_dense(connection, _VECTOR[0], 5) == []
