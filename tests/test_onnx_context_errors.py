"""A native model load or run failure does not take down lexical retrieval."""

import tempfile
import time
from pathlib import Path

import numpy as np
import onnxruntime
import pytest
from context_corpus import corpus as corpus  # noqa: PLC0414 -- pytest fixture
from load_test_sql import load_test_sql
from test_cap_query_tokens import _tokenizer

from atrium.context.retrieve_context import retrieve_context
from atrium.embed.embedder import Embedder
from atrium.rerank.cross_encoder import CrossEncoder
from atrium.serve.context_server import ContextServer
from atrium.serve.serve_context import serve_context


@pytest.fixture
def broken_model(tmp_path, monkeypatch):
    (tmp_path / "model.onnx").write_bytes(b"invalid model")
    _tokenizer().save(str(tmp_path / "tokenizer.json"))

    def cached(repo, name, **kwargs):
        return str(tmp_path / ("tokenizer.json" if name.endswith(".json") else "model.onnx"))

    monkeypatch.setattr("atrium.embed.cached_model_file.cached_model_file", cached)


def test_invalid_protobuf_falls_back_to_words(corpus, broken_model):
    connection, project, state, _ = corpus
    with connection:
        connection.execute(
            load_test_sql("insert_vector"),
            ("history", np.array([1.0, 0.0], dtype=np.float32).tobytes()),
        )
    answer = retrieve_context(
        connection,
        "Server-a",
        project=project,
        lane="auto",
        state=state,
        embedder=Embedder(),
        reranker=CrossEncoder(),
    )
    assert answer["evidence"]
    assert answer["route"]["history_lane"] == "words"
    assert "semantic_unavailable_lexical_fallback" in answer["warnings"]
    assert "rerank_unavailable_fused_order" in answer["warnings"]


def test_invalid_protobuf_still_starts_the_service(corpus, broken_model, monkeypatch):
    _, _, state, index = corpus
    started = []
    monkeypatch.setattr("atrium.serve.serve_context.watch_dense_generation", lambda *_: None)
    monkeypatch.setattr(
        ContextServer, "serve_forever", lambda server: started.append(server.reranker)
    )
    with tempfile.TemporaryDirectory(dir="/tmp") as short:
        path = Path(short) / "context.sock"
        monkeypatch.setattr("atrium.serve.serve_context.context_socket_path", lambda _: path)
        assert serve_context(index, state) == 0
    assert started == [None]


@pytest.mark.parametrize("model", [Embedder, CrossEncoder])
def test_native_run_error_is_translated(model):
    class Session:
        def run(self, *args):
            onnxruntime.InferenceSession(b"invalid", providers=["CPUExecutionProvider"])

    loaded = model()
    loaded._session = Session()
    loaded._tokenizer = _tokenizer()
    loaded._query_tokenizer = _tokenizer()
    with pytest.raises(RuntimeError, match="ONNX"):
        if isinstance(loaded, Embedder):
            loaded.embed(["a"])
        else:
            loaded.score("a", ["b"], time.monotonic() + 10)
