import stat
import threading
from dataclasses import replace

import pytest
from engine_server import EngineServer, filled, waited
from fake_models import FakeEmbedder, install_fake_models

from atrium.context.context_from_index import context_from_index
from atrium.context.retrieve_context import retrieve_context
from atrium.embed.configured_threads import configured_threads
from atrium.embed.cpu_session_options import cpu_session_options
from atrium.server.engine import Engine
from atrium.server.rebuild_index import rebuild_index
from atrium.server.remove_unwanted import remove_unwanted
from atrium.server.server_settings import ServerSettings
from atrium.server.turn_lock import TurnLock

SETTINGS = ServerSettings("1" * 32, "http://127.0.0.1:1", 1, None)


@pytest.fixture(autouse=True)
def reranker(monkeypatch):
    return install_fake_models(monkeypatch)


def test_the_saved_matrix_is_private_and_goes_with_removed_records(tmp_path):
    data = filled(tmp_path / "data")
    saved = data / "dense-matrix.npz"
    saved.write_bytes(b"a matrix of an index deleted since")
    engine = Engine(data, SETTINGS)
    assert len(engine.holder.matrix.ids) == 3
    assert stat.S_IMODE(saved.stat().st_mode) == 0o600
    remove_unwanted(data)
    assert not saved.exists()
    engine.holder.prepare()
    rebuild_index(data)
    assert not saved.exists()


def test_a_folder_without_an_index_starts_and_gets_a_matrix_later(tmp_path):
    empty = tmp_path / "data"
    empty.mkdir()
    engine = Engine(empty, SETTINGS)
    assert engine.holder.matrix is None
    engine.refresh()
    other = filled(tmp_path / "other")
    (other / "index.sqlite3").rename(empty / "index.sqlite3")
    engine.refresh()
    waited(lambda: engine.holder.matrix is not None)


def test_an_index_that_cannot_be_opened_does_not_stop_the_start(tmp_path, capsys):
    data = tmp_path / "data"
    data.mkdir()
    (data / "index.sqlite3").write_text("not a database")
    assert Engine(data, SETTINGS).holder.matrix is None
    assert "not a database" not in capsys.readouterr().err


def test_a_reranker_that_does_not_load_costs_one_line(tmp_path, monkeypatch, capsys):
    def broken():
        raise OSError("/private/path")

    monkeypatch.setattr("atrium.server.engine.CrossEncoder", broken)
    assert Engine(filled(tmp_path / "data"), SETTINGS).reranker is None
    error = capsys.readouterr().err
    assert error.count("\n") == 1
    assert "OSError" in error
    assert "/private/path" not in error


def test_an_embedder_that_does_not_load_stops_the_start(tmp_path, monkeypatch):
    def broken(self, texts):
        raise RuntimeError("/private/path")

    monkeypatch.setattr(FakeEmbedder, "embed", broken)
    data = tmp_path / "data"
    data.mkdir()
    with pytest.raises(ValueError, match="--words-only") as raised:
        Engine(data, SETTINGS)
    assert "/private/path" not in str(raised.value)
    assert "\n" not in str(raised.value)


def test_maintenance_refreshes_the_served_matrix_at_once(tmp_path, monkeypatch):
    refreshed = threading.Event()
    monkeypatch.setattr(Engine, "refresh", lambda self: refreshed.set())
    server = EngineServer(filled(tmp_path / "data"))
    try:
        assert refreshed.wait(10)
    finally:
        server.stop()


def test_only_one_question_is_scored_at_a_time(tmp_path, reranker):
    server = EngineServer(filled(tmp_path / "data"))
    try:
        lock = server.app.state.engine.lock
        asked = [
            threading.Thread(target=server.call, args=("context",), kwargs={"query": "beta"})
            for _ in range(3)
        ]
        reranker.gate.clear()
        for one in asked:
            one.start()
        # All three arrived: one holds the lock and is inside, two wait for it.
        waited(lambda: lock._taken - lock._serving == 3 and reranker.inside == 1)
        assert (reranker.inside, reranker.questions) == (1, 1)
        reranker.gate.set()
        for one in asked:
            one.join(20)
        assert reranker.questions >= 3
        assert reranker.most == 1
    finally:
        reranker.gate.set()
        server.stop()


def test_a_waiting_question_gets_the_turn_before_the_next_batch():
    lock = TurnLock()
    order = []

    def question():
        with lock:
            order.append("question")

    with lock:
        order.append("batch")
        waiting = threading.Thread(target=question)
        waiting.start()
        waited(lambda: lock._taken - lock._serving == 2)
    with lock:
        order.append("batch")
    waiting.join(5)
    assert order == ["batch", "question", "batch"]


def test_a_resolved_workspace_excludes_a_project(tmp_path):
    with pytest.raises(ValueError, match="workspace"):
        retrieve_context(None, "x", project=tmp_path, workspace="w")
    with pytest.raises(ValueError, match="workspace"):
        context_from_index(tmp_path / "i", "x", project=tmp_path, workspace="w")


def test_threads_are_unchanged_when_not_configured(monkeypatch):
    import onnxruntime

    monkeypatch.delenv("ATRIUM_THREADS", raising=False)
    assert configured_threads() is None
    assert (
        cpu_session_options().intra_op_num_threads
        == onnxruntime.SessionOptions().intra_op_num_threads
    )
    monkeypatch.setenv("ATRIUM_THREADS", "3")
    assert cpu_session_options().intra_op_num_threads == 3


@pytest.mark.parametrize("value", ["0", "-1", "two", "1.5", ""])
def test_a_thread_count_that_is_not_a_positive_number_raises(monkeypatch, value):
    monkeypatch.setenv("ATRIUM_THREADS", value)
    with pytest.raises(ValueError, match="ATRIUM_THREADS"):
        configured_threads()


def test_a_stopped_engine_ends_its_model_run_and_starts_no_other(tmp_path):
    engine = Engine(filled(tmp_path / "data"), replace(SETTINGS, words_only=True))
    ran = []

    inside = threading.Event()

    def run(name):
        with engine.lock:
            if name == "first":
                inside.set()
                # Still running when the stop arrives and queues for the lock.
                waited(lambda: engine.lock._taken - engine.lock._serving == 2)
            ran.append(name)

    threading.Thread(target=run, args=("first",), daemon=True).start()
    assert inside.wait(10)
    engine.stop()
    assert ran == ["first"]
    late = threading.Thread(target=run, args=("late",), daemon=True)
    late.start()
    late.join(0.2)
    assert ran == ["first"]
