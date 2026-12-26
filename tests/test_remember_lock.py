"""A refresh can own the index without preventing a durable correction."""

import sqlite3
from contextlib import closing

import pytest
from load_test_sql import load_test_sql
from test_remember import _indexed_episode, _remember

from atrium.cli import main
from atrium.context.read_supersessions import read_supersessions
from atrium.store.open_store import open_store
from atrium.synthesize.has_record import has_record


@pytest.mark.parametrize("correction", [False, True])
def test_a_busy_index_defers_search_without_losing_the_statement(tmp_path, monkeypatch, correction):
    state, target = _indexed_episode(tmp_path, monkeypatch)
    index = state / "index.sqlite3"
    connect = sqlite3.connect

    def impatient(*args, **kwargs):
        connection = connect(*args, timeout=0.01, **kwargs)
        # Keep the short timeout even when open_store asks SQLite for thirty seconds.
        connection.set_authorizer(
            lambda action, name, *_: (
                sqlite3.SQLITE_IGNORE
                if action == sqlite3.SQLITE_PRAGMA and name == "busy_timeout"
                else sqlite3.SQLITE_OK
            )
        )
        return connection

    with closing(open_store(index)) as writer, monkeypatch.context() as patch:
        writer.execute(load_test_sql("remember/hold_writer"))
        patch.setattr(sqlite3, "connect", impatient)
        receipt = _remember(state, [target] if correction else [])
        assert receipt["searchable_now"] is False
        assert receipt["record_id"] is None
        assert has_record(state / "synthesis", receipt["job_key"])

    assert main(["ingest-synthesis"]) == 0
    with closing(open_store(index, read_only=True)) as reader:
        assert reader.execute(load_test_sql("count_records")).fetchone() == (2,)
        assert (target in read_supersessions(reader, [target])) is correction
