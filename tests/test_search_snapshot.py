"""One plain search, and the hosts shown with it, come from one index state."""

from contextlib import closing

import numpy as np
import pytest
from load_test_sql import load_test_sql

from atrium.commands.run_search import run_search
from atrium.context.annotate_hosts import annotate_hosts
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


def _rewrite_before_hosts_are_read(index, monkeypatch):
    """Commit a new host between the ranking read and the host read of an MCP answer."""

    def _writes_first(connection, items):
        with closing(open_store(index)) as writer:
            _replace(writer, "r", "rewritten", ("after-host",))
        annotate_hosts(connection, items)

    monkeypatch.setattr("atrium.adapters.rendered_hits.annotate_hosts", _writes_first)


def test_the_mcp_search_tool_answers_from_one_state(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    from atrium.adapters.atrium_search import atrium_search

    index = tmp_path / "index.sqlite3"
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    monkeypatch.setattr("atrium.adapters.atrium_search.INDEX", index)
    with closing(open_store(index)) as writer:
        _replace(writer, "r", "zanzibar", ("before-host",))
    _rewrite_before_hosts_are_read(index, monkeypatch)
    found = atrium_search("zanzibar", lane="words")
    assert [(item["record_id"], item["hosts"]) for item in found] == [("r", ["before-host"])]


def test_the_hosted_search_tool_answers_from_one_state(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    from engine_server import EngineServer

    data = tmp_path / "data"
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    server = EngineServer(data, words_only=True)
    try:
        with closing(open_store(data / "index.sqlite3")) as writer:
            _replace(writer, "r", "zanzibar", ("before-host",))
        _rewrite_before_hosts_are_read(data / "index.sqlite3", monkeypatch)
        failed, text, found = server.call("search", query="zanzibar")
    finally:
        server.stop()
    assert not failed, text
    assert [(i["record_id"], i["hosts"]) for i in found["result"]] == [("r", ["before-host"])]
