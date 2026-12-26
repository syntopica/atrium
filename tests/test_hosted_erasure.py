"""An erased conversation stays erased on the server, whatever writes next."""

import numpy as np
import pytest
from engine_server import filled
from fake_models import install_fake_models
from load_test_sql import load_test_sql
from server_memory import PROJECT, access_key, exported, send

from atrium.context.build_dense_matrix import build_dense_matrix
from atrium.serve import dense_matrix_holder as holding
from atrium.serve.dense_matrix_file import dense_matrix_file
from atrium.server.embed_received import embed_received
from atrium.server.hosted_refusal_error import HostedRefusalError
from atrium.server.import_source_file import import_source_file
from atrium.server.init_server import init_server
from atrium.server.remove_unwanted import remove_unwanted
from atrium.server.save_hosted_memory import save_hosted_memory
from atrium.server.server_settings import ServerSettings
from atrium.server.turn_lock import TurnLock
from atrium.store.open_store import open_store

ERASED = b"alpha\n#erasures-listed\n#erased alpha\n"


@pytest.fixture(autouse=True)
def models(monkeypatch):
    install_fake_models(monkeypatch)


def server_folder(data):
    init_server(data, ServerSettings("1" * 32, "http://127.0.0.1:1", 1, None, words_only=True))
    return data


@pytest.mark.parametrize(
    "later", [b"", b"robot\n", b"robot\n#erasures-listed\n"], ids=["empty", "legacy", "marked"]
)
def test_a_later_list_does_not_forget_an_erasure(tmp_path, later):
    data = server_folder(tmp_path / "data")
    assert import_source_file(data, "excluded", ERASED)
    assert import_source_file(data, "excluded", later)
    record = exported("alpha", project=PROJECT)
    assert send(data, [record], access_key()) == {record.job_key: "excluded"}


def test_a_hosted_memory_of_an_erased_conversation_is_refused(tmp_path):
    data = server_folder(tmp_path / "data")
    send(data, [exported("alpha", project=PROJECT)])
    payload = {"title": "Shelf", "summary": "The kettle.", "facts": [], "open_ends": []}
    connection = open_store(data / "index.sqlite3")
    try:
        first = save_hosted_memory(data, connection, payload, PROJECT, access_key())
        conversation = connection.execute(
            load_test_sql("select_conversation_of_record"), (first["record_id"],)
        ).fetchone()[0]
        name = conversation.removeprefix("synthesis/")
        import_source_file(data, "excluded", f"{name}\n".encode())
        with pytest.raises(HostedRefusalError, match="forgotten"):
            save_hosted_memory(data, connection, payload, PROJECT, access_key())
    finally:
        connection.close()


def test_an_erasure_not_yet_removed_is_not_embedded(tmp_path):
    data = server_folder(tmp_path / "data")
    send(data, [exported("alpha", project=PROJECT), exported("beta", project=PROJECT)])
    import_source_file(data, "excluded", ERASED)
    assert embed_received(data, TurnLock()) == 1
    connection = open_store(data / "index.sqlite3", read_only=True)
    try:
        assert len(build_dense_matrix(connection).ids) == 1
    finally:
        connection.close()


def erase(data):
    import_source_file(data, "excluded", ERASED)
    remove_unwanted(data)


def test_a_save_in_flight_does_not_outlive_the_erasure(tmp_path, monkeypatch):
    data = filled(tmp_path / "data")
    holder = holding.DenseMatrixHolder(data / "index.sqlite3", dense_matrix_file(data))
    save = holding.save_dense_matrix

    def erased_first(matrix, path):
        erase(data)
        save(matrix, path)

    monkeypatch.setattr(holding, "save_dense_matrix", erased_first)
    holder._build()
    assert not list(data.glob("dense-matrix.npz*"))


def test_a_save_that_cannot_be_checked_leaves_no_file(tmp_path, monkeypatch):
    data = filled(tmp_path / "data")
    holder = holding.DenseMatrixHolder(data / "index.sqlite3", dense_matrix_file(data))
    live = holder._live_generation
    calls = []

    def fails_after_the_save():
        calls.append(None)
        if len(calls) > 1:
            raise OSError("unreadable")
        return live()

    monkeypatch.setattr(holder, "_live_generation", fails_after_the_save)
    holder._build()
    assert not list(data.glob("dense-matrix.npz*"))


def test_a_save_that_fails_halfway_leaves_no_partial(tmp_path, monkeypatch):
    data = filled(tmp_path / "data")
    holder = holding.DenseMatrixHolder(data / "index.sqlite3", dense_matrix_file(data))

    def full_disk(handle, **_arrays):
        handle.write(b"vectors")
        raise OSError("disk full")

    monkeypatch.setattr(np, "savez", full_disk)
    holder._build()
    assert not list(data.glob("dense-matrix.npz*"))
