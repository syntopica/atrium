"""Who holds the model lock, and who gets it next."""

import threading

import pytest
from engine_server import EngineServer, filled, waited
from fake_models import FakeEmbedder, install_fake_models
from server_memory import exported, send

from atrium.server.embed_received import embed_received
from atrium.server.turn_lock import TurnLock


@pytest.fixture(autouse=True)
def reranker(monkeypatch):
    return install_fake_models(monkeypatch)


def held(lock):
    """How many callers hold ``lock`` or wait for it."""
    return lock._taken - lock._serving


def test_a_waiting_question_gets_in_between_two_batches(tmp_path, monkeypatch):
    data = filled(tmp_path / "data")
    send(data, [exported(f"conv-{number}") for number in range(6)])
    lock = TurnLock()
    order = []

    def question():
        with lock:
            order.append("question")

    waiting = threading.Thread(target=question)

    class Asked(FakeEmbedder):
        def embed(self, texts):
            # A batch's memory grows with its size, and a question waits for all of it.
            assert len(texts) <= 4
            if not order:
                waiting.start()
                waited(lambda: held(lock) == 2)
            order.append("batch")
            return super().embed(texts)

    monkeypatch.setattr("atrium.server.embed_received.Embedder", Asked)
    embed_received(data, lock)
    waiting.join(5)
    assert order == ["batch", "question", "batch"]


def test_search_embeds_only_while_it_holds_the_lock(tmp_path, monkeypatch):
    server = EngineServer(filled(tmp_path / "data"))
    try:
        engine = server.app.state.engine
        real = engine.embedder.embed
        holders = []

        def watched(texts):
            holders.append(held(engine.lock))
            return real(texts)

        monkeypatch.setattr(engine.embedder, "embed", watched)
        assert not server.call("search", query="beta")[0]
        assert holders == [1]
    finally:
        server.stop()
