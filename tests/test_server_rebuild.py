"""The index of a server folder: what it holds, rebuilt, and its vectors."""

import threading

import numpy as np
import pytest
from load_test_sql import load_test_sql
from server_memory import PROJECT, exported, rows, send

from atrium.commands.run_ingest_notes import run_ingest_notes
from atrium.commands.run_ingest_synthesis import run_ingest_synthesis
from atrium.server import embed_received as embedding
from atrium.server.embed_received import embed_received
from atrium.server.import_pages import import_pages
from atrium.server.maintain import maintain
from atrium.server.rebuild_index import rebuild_index
from atrium.store.open_store import open_store
from atrium.sync.served_pages import served_pages
from atrium.sync.served_records import served_records
from atrium.synthesize.write_record import write_record


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    (tmp_path / "data").mkdir(mode=0o700)
    return tmp_path / "data"


def _index(data):
    return data / "index.sqlite3"


def _local_index(tmp_path, records, pages_root):
    """The computer's own index over the same records and pages."""
    state = tmp_path / "state"
    for record in records:
        write_record(state / "synthesis", record.job_key, {**record.record, "workspace": PROJECT})
    index = state / "index.sqlite3"
    run_ingest_synthesis(index)
    run_ingest_notes(index, pages_root, "brain", (), sweep=True)
    return index


def _computer(tmp_path):
    root = tmp_path / "notes"
    (root / "projects").mkdir(parents=True)
    (root / "projects" / "demo.md").write_bytes(b"# Demo\r\n\r\nThe kettle is blue.\r\n")
    index = _local_index(tmp_path, [exported("conv"), exported("other", "ep-2")], root)
    connection = open_store(index)
    try:
        records = list(served_records(connection, tmp_path / "state" / "synthesis", frozenset()))
        pages = list(served_pages(connection, {"brain": root}, frozenset()))
    finally:
        connection.close()
    return index, records, pages


def _send_all(data, records, pages):
    send(data, records)
    connection = open_store(_index(data))
    try:
        import_pages(data, connection, pages)
    finally:
        connection.close()


def test_the_server_index_has_the_same_rows_as_the_local_one(data, tmp_path):
    local, records, pages = _computer(tmp_path)
    assert (len(records), len(pages)) == (2, 1)

    _send_all(data, records, pages)

    assert rows(_index(data)) == rows(local)


def test_a_deleted_server_folder_comes_back_equal(data, tmp_path):
    local, records, pages = _computer(tmp_path)
    _send_all(data, records, pages)
    (data / "index.sqlite3").unlink()

    rebuild_index(data)
    assert rows(_index(data)) == rows(local)

    second = tmp_path / "second"
    second.mkdir()
    _send_all(second, records, pages)
    assert rows(_index(second)) == rows(local)


class _Embedder:
    def __init__(self, *args, **kwargs):
        self.batches = []

    def embed(self, texts):
        return np.ones((len(texts), 384), dtype=np.float32)


def _vectors(data):
    connection = open_store(_index(data))
    try:
        return connection.execute(load_test_sql("server/count_vectors")).fetchone()[0]
    finally:
        connection.close()


def test_received_records_get_vectors_in_batches_that_free_the_engine(data, monkeypatch):
    class Lock:
        taken = 0

        def __enter__(self):
            self.taken += 1

        def __exit__(self, *args):
            return None

    monkeypatch.setattr(embedding, "Embedder", _Embedder)
    send(data, [exported(f"conv-{number}") for number in range(40)])
    lock = Lock()

    assert embed_received(data, lock) == 40
    assert (lock.taken, _vectors(data)) == (2, 40)
    assert embed_received(data, lock) == 0


def test_a_rebuild_keeps_the_vectors_of_unchanged_text(data, monkeypatch):
    monkeypatch.setattr(embedding, "Embedder", _Embedder)
    send(data, [exported("conv")])
    embed_received(data, threading.Lock())

    rebuild_index(data)

    assert _vectors(data) == 1


def test_words_only_loads_no_model(data, monkeypatch):
    monkeypatch.setattr(embedding, "Embedder", None)
    send(data, [exported("conv")])

    maintain(data, threading.Lock(), words_only=True)

    assert _vectors(data) == 0


def test_a_rebuild_that_fails_leaves_the_old_index(data, monkeypatch):
    from atrium.server import rebuild_index as module

    send(data, [exported("conv")])
    before = rows(_index(data))
    monkeypatch.setattr(module, "index_conversation", lambda *args: (_ for _ in ()).throw(OSError))

    with pytest.raises(OSError):
        rebuild_index(data)

    assert rows(_index(data)) == before
    assert not (data / "rebuild").exists()
