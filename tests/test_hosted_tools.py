import json
import time
from pathlib import Path

import pytest
from engine_server import EngineServer, filled
from fake_models import FakeEmbedder, install_fake_models
from server_memory import PROJECT

from atrium.context.build_dense_matrix import build_dense_matrix
from atrium.context.context_from_index import context_from_index
from atrium.context.finish_margin_s import FINISH_MARGIN_S
from atrium.store.open_store import open_store

QUESTION = "the durable decision of beta"


@pytest.fixture
def reranker(monkeypatch):
    return install_fake_models(monkeypatch)


@pytest.fixture
def server(tmp_path, reranker):
    opened = EngineServer(filled(tmp_path / "data"))
    yield opened
    opened.stop()


def ids(items):
    return [item["record_id"] for item in items]


def test_hosted_and_local_context_return_the_same_evidence(server, reranker):
    index = server.data / "index.sqlite3"
    connection = open_store(index, read_only=True)
    matrix = build_dense_matrix(connection)
    connection.close()
    local = context_from_index(
        index,
        QUESTION,
        state=server.data,
        embedder=FakeEmbedder(),
        dense_matrix=matrix,
        reranker=reranker,
    )
    failed, text, hosted = server.call("context", query=QUESTION)
    assert not failed, text
    assert ids(hosted["evidence"]) == ids(local["evidence"])
    assert [i["text"] for i in hosted["evidence"]] == [i["text"] for i in local["evidence"]]
    assert set(hosted) == {
        "served_by",
        "freshness",
        "evidence",
        "retired",
        "warnings",
        "index_status",
        "degraded",
        "requires_live_verification",
        "truncated",
        "steps",
    }
    assert [step["pass"] for step in hosted["steps"]] == [step["pass"] for step in local["steps"]]
    assert hosted["steps"][-1]["stop_reason"] == "complete"
    assert hosted["steps"][-1]["scored"] == local["steps"][-1]["scored"]
    assert hosted["served_by"] == "hosted"
    assert hosted["freshness"]["source_age_seconds"] is None
    assert hosted["degraded"] is False, hosted["warnings"]
    assert not [w for w in hosted["warnings"] if w.startswith(("refresh_", "configuration_"))]


def test_no_answer_contains_a_path_of_the_server(server):
    calls = [
        ("context", {"query": QUESTION}),
        ("search", {"query": QUESTION}),
        ("recall", {"project": "demo"}),
    ]
    for tool, arguments in calls:
        failed, text, structured = server.call(tool, **arguments)
        answer = text + json.dumps(structured)
        assert not failed, answer
        assert "beta" in answer
        assert str(server.data) not in answer
        assert str(Path.home()) not in answer


@pytest.mark.parametrize("project", ["/etc", "~"])
def test_an_argument_that_is_a_path_is_an_unknown_project(server, project):
    for tool, arguments in [
        ("context", {"query": "x"}),
        ("search", {"query": "x"}),
        ("recall", {}),
    ]:
        failed, text, _ = server.call(tool, project=project, **arguments)
        assert failed
        assert "no project has that name" in text


def test_a_project_name_scopes_every_read(server):
    for tool, arguments in [("context", {"query": QUESTION}), ("search", {"query": QUESTION})]:
        for project in ("demo", PROJECT):
            failed, text, _ = server.call(tool, project=project, **arguments)
            assert not failed, text
            assert "beta" in text
    failed, _, structured = server.call("recall", project="demo", limit=2)
    assert not failed
    assert [item["provider"] for item in structured["result"]] == ["synthesis"] * 2


def test_search_is_semantic_and_falls_back_to_words(server, monkeypatch):
    def lanes():
        return {item["lane"] for item in server.call("search", query=QUESTION)[2]["result"]}

    assert lanes() - {"words", "substring"}

    def broken(texts):
        raise RuntimeError("secret question")

    monkeypatch.setattr(server.app.state.engine.embedder, "embed", broken)
    assert lanes() <= {"words", "substring"}


def test_an_unreviewed_memory_is_searchable_but_not_evidence(server):
    failed, text, _ = server.call(
        "remember", project="demo", title="Kettle", summary="The kettle lives on the shelf."
    )
    assert not failed, text
    assert "kettle" in server.call("search", query="kettle shelf")[1]
    assert "kettle" not in json.dumps(server.call("context", query="kettle shelf")[2]["evidence"])
    assert "kettle" not in server.call("recall", project="demo")[1]


@pytest.mark.parametrize(
    ("tool", "arguments", "named"),
    [
        ("context", {"query": "x", "limit": 21}, "limit"),
        ("context", {"query": "x", "limit": 0}, "limit"),
        ("context", {"query": "x", "max_chars": 40001}, "max_chars"),
        ("context", {"query": "  "}, "query"),
        ("context", {"query": "x" * 4001}, "4000"),
        ("context", {"query": "x", "lane": "substring"}, "lane"),
        ("search", {"query": "x", "limit": 21}, "limit"),
        ("search", {"query": "x" * 4001}, "4000"),
        ("search", {"query": ""}, "query"),
        ("search", {"query": "x", "extra": 1}, "extra"),
        ("recall", {"project": "demo", "limit": 0}, "limit"),
        ("recall", {"project": "demo", "cwd": "/etc"}, "cwd"),
    ],
)
def test_values_over_the_limits_are_refused(server, tool, arguments, named):
    failed, text, _ = server.call(tool, **arguments)
    assert failed
    assert named in text


def test_words_only_loads_no_model(tmp_path, reranker, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a model was built")

    data = filled(tmp_path / "data")
    (data / "dense-matrix.npz").write_bytes(b"old vectors")
    for name in ("query_embedder", "CrossEncoder", "DenseMatrixHolder"):
        monkeypatch.setattr(f"atrium.server.engine.{name}", refuse)
    server = EngineServer(data, words_only=True)
    try:
        engine = server.app.state.engine
        assert (engine.holder, engine.embedder, engine.reranker) == (None, None, None)
        assert "beta" in server.call("context", query=QUESTION)[1]
        assert "beta" in server.call("search", query=QUESTION)[1]
        assert not (data / "dense-matrix.npz").exists()
    finally:
        server.stop()


@pytest.mark.parametrize(("lane", "seconds"), [("auto", 8.0), ("dense", 3.0)])
def test_a_question_gets_longer_to_rerank_than_a_prompt_hook(server, reranker, lane, seconds):
    before = time.monotonic()
    failed, text, _ = server.call("context", query=QUESTION, lane=lane)
    assert not failed, text
    assert before + seconds <= reranker.deadline <= time.monotonic() + seconds


def test_the_wait_for_other_questions_shortens_the_rerank(server, reranker, monkeypatch):
    monkeypatch.setattr("atrium.server.tools.hosted_context.hosted_wait_s", lambda _: 2.0)
    failed, text, _ = server.call("context", query=QUESTION)
    assert not failed, text
    assert reranker.deadline <= time.monotonic() + 2.0 - FINISH_MARGIN_S
