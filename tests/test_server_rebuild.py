"""The index of a server folder: what it holds, rebuilt, and its vectors."""

import threading
import time
from dataclasses import replace

import numpy as np
import pytest
from initialize_server_data import initialize_server_data
from load_test_sql import load_test_sql
from server_memory import PROJECT, access_key, exported, marks, rows, send

from atrium.commands.run_ingest_notes import run_ingest_notes
from atrium.commands.run_ingest_synthesis import run_ingest_synthesis
from atrium.ingest.record_identity import record_identity
from atrium.server import embed_received as embedding
from atrium.server.add_key import add_key
from atrium.server.embed_received import embed_received
from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.import_pages import import_pages
from atrium.server.import_source_file import import_source_file
from atrium.server.init_server import init_server
from atrium.server.maintain import maintain
from atrium.server.read_keys import read_keys
from atrium.server.rebuild_index import rebuild_index
from atrium.server.remove_unwanted import remove_unwanted
from atrium.server.revoke_key import revoke_key
from atrium.server.server_settings import ServerSettings
from atrium.store.open_store import open_store
from atrium.sync.served_pages import served_pages
from atrium.sync.served_records import served_records
from atrium.synthesize.choose_served_records import choose_served_records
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
    initialize_server_data(data)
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
    initialize_server_data(data)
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
    initialize_server_data(data)
    from atrium.server import rebuild_index as module

    send(data, [exported("conv")])
    before = rows(_index(data))
    monkeypatch.setattr(module, "index_conversation", lambda *args: (_ for _ in ()).throw(OSError))

    with pytest.raises(OSError):
        rebuild_index(data)

    assert rows(_index(data)) == before
    assert not (data / "rebuild").exists()


def test_embedding_waits_for_a_writer_without_holding_the_engine(data, monkeypatch):
    ready = threading.Event()

    class Waiting(_Embedder):
        def __init__(self, *args, **kwargs):
            ready.set()

    monkeypatch.setattr(embedding, "Embedder", Waiting)
    send(data, [exported("conv")])
    engine = threading.Lock()
    worker = threading.Thread(target=embed_received, args=(data, engine))
    with hold_data_lock(data):
        worker.start()
        assert ready.wait(10)
        time.sleep(0.2)
        free = engine.acquire(blocking=False)
        if free:
            engine.release()
    worker.join(10)

    assert free


def _declaring(conversation_id, targets, at="2026-10-01T00:00:00Z", **kwargs):
    record = exported(conversation_id, **kwargs)
    record.record["supersedes"] = targets
    record.record["authored_at"] = at
    return record


def _assert_marks_equal_a_rebuild(data):
    before = marks(_index(data))
    rebuild_index(data)
    assert marks(_index(data)) == before
    return [mark[:2] for mark in before]


def _identity(conversation_id):
    return record_identity(f"synthesis/{conversation_id}", f"{conversation_id}-ep-1")


def test_the_marks_are_those_of_a_rebuild_after_every_path(data):
    initialize_server_data(data)
    target = _identity("t")
    import_source_file(data, "recipes", b'{"model_priority": ["model-a"]}')
    first = _declaring("a", [target], "2026-10-01T00:00:00Z")
    second = _declaring("b", [target], "2026-10-02T00:00:00Z")
    send(data, [exported("t"), exported("keep"), first, second])
    assert _assert_marks_equal_a_rebuild(data) == [(target, _identity("b"))]

    # The winner withdraws its declaration: the other one marks again.
    send(data, [exported("b")])
    assert _assert_marks_equal_a_rebuild(data) == [(target, _identity("a"))]

    # A variant that is not served declares nothing, also after a removal.
    served = exported("v", model="model-a")
    unserved = _declaring("v", [_identity("keep")], model="model-b")
    send(data, [served, unserved, exported("gone")])
    import_source_file(data, "excluded", b"gone\n")
    remove_unwanted(data)
    assert _assert_marks_equal_a_rebuild(data) == [(target, _identity("a"))]

    # A key moving to another conversation takes its declaration with it.
    moved = replace(first, record={**first.record, "conversation_id": "c", "episode_id": "c-ep-1"})
    send(data, [moved])
    assert _assert_marks_equal_a_rebuild(data) == [(target, _identity("c"))]

    import_source_file(data, "excluded", b"c\ngone\n")
    remove_unwanted(data)
    assert _assert_marks_equal_a_rebuild(data) == []


def test_a_record_of_the_source_is_chosen_before_any_other(data):
    init_server(
        data,
        ServerSettings("0" * 32, "https://memory.example.com", 8765, None, words_only=True),
    )
    (old,) = read_keys(data).values()
    import_source_file(data, "recipes", b'{"model_priority": ["model-b", "model-a"]}')
    mine = exported("conv", model="model-a", summary="from the source")
    theirs = exported("conv", model="model-b", summary="from another")
    send(data, [theirs], access_key("other", source=False))
    send(data, [mine], old)

    def served():
        return [row[1] for row in rows(_index(data))]

    assert len(served()) == 1
    assert "from the source" in served()[0]
    # A replaced source key still counts, in an import, a removal and a rebuild.
    revoke_key(data, "source")
    add_key(data, "laptop", frozenset({"sync"}), source=True)
    send(data, [theirs], access_key("other", source=False))
    assert "from the source" in served()[0]
    rebuild_index(data)
    assert "from the source" in served()[0]


def test_the_local_choice_does_not_prefer_a_sender(data):
    records = [
        {"episode_id": "e", "model_requested": "a", "received_from": "source"},
        {"episode_id": "e", "model_requested": "b"},
    ]

    assert choose_served_records(records, ["b", "a"])["e"]["model_requested"] == "b"
