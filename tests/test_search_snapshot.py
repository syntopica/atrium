"""One plain search, and the hosts shown with it, come from one index state."""

from contextlib import closing

import numpy as np
from load_test_sql import load_test_sql

from atrium.commands.run_search import run_search
from atrium.record import Record
from atrium.retrieve.search import search
from atrium.store.open_store import open_store
from atrium.store.read_record_hosts import read_record_hosts
from atrium.store.write_conversation import write_conversation


def _replace(connection, record_id, text, hosts=()):
    record = Record(
        record_id, record_id, "c", "sha", "fixture", "synthesis", text, None, None, None, 0, hosts
    )
    with connection:
        write_conversation(connection, "c", [record])
        connection.execute(
            load_test_sql("insert_vector"), (record_id, np.array([1.0, 0.0], np.float32).tobytes())
        )


def test_a_write_between_the_word_and_dense_lanes_is_not_seen(tmp_path):
    index = tmp_path / "index.sqlite3"
    with closing(open_store(index)) as writer:
        _replace(writer, "old", "zanzibar before")

        class _Writes:
            def embed(self, texts):
                _replace(writer, "new", "after")
                return np.array([[1.0, 0.0]], np.float32)

        with closing(open_store(index, read_only=True)) as reader:
            hits = search(reader, "zanzibar", 5, embedder=_Writes())
            assert [hit.record_id for hit in hits] == ["old"]
            assert not reader.in_transaction


def test_hosts_are_read_from_the_state_the_hits_came_from(tmp_path, monkeypatch, capsys):
    index = tmp_path / "index.sqlite3"
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    with closing(open_store(index)) as writer:
        _replace(writer, "r", "zanzibar", ("before-host",))

        def _writes_first(connection, record_ids):
            _replace(writer, "r", "rewritten", ("after-host",))
            return read_record_hosts(connection, record_ids)

        monkeypatch.setattr("atrium.commands.run_search.read_record_hosts", _writes_first)
        assert run_search(index, "zanzibar", 5, "words") == 0
    out = capsys.readouterr().out
    assert "before-host" in out
    assert "after-host" not in out
