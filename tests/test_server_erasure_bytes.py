"""An erasure on the server leaves no byte of the text in the index or its log."""

import sqlite3
import threading

import pytest
from fake_models import install_fake_models
from load_test_sql import load_test_sql
from server_memory import PROJECT, exported, send

from atrium.server.import_source_file import import_source_file
from atrium.server.init_server import init_server
from atrium.server.maintain import maintain
from atrium.server.remove_unwanted import remove_unwanted
from atrium.server.server_settings import ServerSettings
from atrium.store.open_store import open_store

SENTINEL = "qzxsentinelword"
ERASED = b"alpha\n#erasures-listed\n#erased alpha\n"


@pytest.fixture(autouse=True)
def models(monkeypatch):
    install_fake_models(monkeypatch)


def filled(data):
    init_server(data, ServerSettings("1" * 32, "http://127.0.0.1:1", 1, None, words_only=True))
    send(data, [exported("alpha", summary=f"the {SENTINEL} decision", project=PROJECT)])
    send(data, [exported("beta", project=PROJECT)])
    return data


def holds_sentinel(data):
    stores = [data / "index.sqlite3", data / "index.sqlite3-wal"]
    return any(SENTINEL.encode() in path.read_bytes() for path in stores if path.exists())


@pytest.mark.parametrize("first", [None, b"alpha\n#erasures-listed\n"], ids=["direct", "hidden"])
def test_no_byte_of_an_erased_conversation_stays(tmp_path, first):
    data = filled(tmp_path / "data")
    # A connection left open keeps the log on disk, as a serving process does.
    held = sqlite3.connect(data / "index.sqlite3")
    held.execute(load_test_sql("count_records")).fetchall()
    assert holds_sentinel(data)
    if first:
        import_source_file(data, "excluded", first)
        remove_unwanted(data)
    import_source_file(data, "excluded", ERASED)
    remove_unwanted(data)
    assert not holds_sentinel(data)
    held.close()


def test_a_record_indexed_again_before_the_removal_leaves_no_byte(tmp_path):
    data = filled(tmp_path / "data")
    import_source_file(data, "excluded", ERASED)
    # A push replays its journal before the removals get their turn.
    (data / "unindexed.json").write_text('{"conversations": ["alpha"], "records": [], "pages": []}')
    maintain(data, threading.Lock(), words_only=True)
    assert not holds_sentinel(data)


def impatient(path):
    connection = open_store(path)
    connection.execute(load_test_sql("short_busy_timeout"))
    return connection


def test_a_busy_log_is_truncated_at_the_next_start(tmp_path, monkeypatch):
    monkeypatch.setattr("atrium.server.remove_unwanted.open_store", impatient)
    data = filled(tmp_path / "data")
    reader = sqlite3.connect(data / "index.sqlite3")
    reader.execute(load_test_sql("begin"))
    reader.execute(load_test_sql("count_records")).fetchall()
    import_source_file(data, "excluded", ERASED)
    maintain(data, threading.Lock(), words_only=True)
    assert holds_sentinel(data)
    assert not (data / "applied-removals").exists()
    reader.rollback()
    reader.close()
    maintain(data, threading.Lock(), words_only=True)
    assert not holds_sentinel(data)
    assert (data / "applied-removals").exists()


def test_an_erasure_already_done_is_not_checkpointed_again(tmp_path):
    data = filled(tmp_path / "data")
    import_source_file(data, "excluded", ERASED)
    remove_unwanted(data)
    reader = sqlite3.connect(data / "index.sqlite3")
    reader.execute(load_test_sql("begin"))
    reader.execute(load_test_sql("count_records")).fetchall()
    send(data, [exported("gamma", project=PROJECT)])
    remove_unwanted(data)  # raises if it asked the busy log to truncate again
    reader.close()
