"""`project` scopes every read, and a broken embedder is seen."""

import json
import sqlite3

import pytest
from engine_server import EngineServer, filled
from fake_models import install_fake_models
from hosted_memory import in_project
from server_memory import send

from atrium.server.embed_received import embed_received
from atrium.server.turn_lock import TurnLock

QUESTION = "the durable decision of zeppelin"


@pytest.fixture(autouse=True)
def reranker(monkeypatch):
    return install_fake_models(monkeypatch)


@pytest.fixture
def server(tmp_path):
    data = filled(tmp_path / "data")
    send(data, [in_project("zeppelin", "[HOME]/p/other")])
    embed_received(data, TurnLock())
    opened = EngineServer(data)
    yield opened
    opened.stop()


def answered(server, tool, **arguments):
    failed, text, structured = server.call(tool, **arguments)
    assert not failed, text
    return json.dumps(structured)


def break_embedder(server, monkeypatch, error):
    def broken(texts):
        raise error

    monkeypatch.setattr(server.app.state.engine.embedder, "embed", broken)


@pytest.mark.parametrize("tool", ["context", "search"])
def test_a_project_leaves_the_others_out(server, tool):
    assert "zeppelin" in answered(server, tool, query=QUESTION)
    assert "zeppelin" not in answered(server, tool, query=QUESTION, project="demo")


def test_the_words_fallback_is_scoped_too(server, monkeypatch):
    break_embedder(server, monkeypatch, RuntimeError())
    assert "zeppelin" in answered(server, "search", query=QUESTION)
    assert "zeppelin" not in answered(server, "search", query=QUESTION, project="demo")


def test_recall_leaves_the_other_projects_out(server):
    answer = answered(server, "recall", project="demo")
    assert "beta" in answer
    assert "zeppelin" not in answer


@pytest.mark.parametrize("kind", [RuntimeError, Exception])
def test_an_embedder_that_breaks_leaves_the_words_and_a_trace(server, monkeypatch, caplog, kind):
    break_embedder(server, monkeypatch, kind("secret question"))
    answer = answered(server, "search", query=QUESTION)
    assert "zeppelin" in answer
    assert f"semantic search failed: {kind.__name__}" in caplog.text
    assert "secret question" not in caplog.text
    log = next(server.data.glob("access-*.jsonl")).read_text()
    assert json.loads(log.splitlines()[-1])["status"] == 200


def test_a_broken_index_is_a_failed_search(server, monkeypatch):
    def broken(*arguments):
        raise sqlite3.OperationalError("secret question")

    monkeypatch.setattr("atrium.retrieve.search_hybrid.search_dense", broken)
    failed, text, _ = server.call("search", query=QUESTION)
    assert failed
    assert "the search failed" in text
