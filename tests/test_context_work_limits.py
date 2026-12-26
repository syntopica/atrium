"""The prompt path pays only for the candidates and preparation it uses."""

import tempfile
import time
from pathlib import Path

import numpy as np
from context_corpus import corpus as corpus  # noqa: PLC0414 -- pytest fixture
from test_cap_query_tokens import _tokenizer
from test_context_service import FakeEmbedder
from test_partial_rerank import _HITS

from atrium.context.context_hits import context_hits
from atrium.context.score_until_deadline import score_until_deadline
from atrium.rerank.cross_encoder import CrossEncoder
from atrium.serve.context_server import ContextServer
from atrium.serve.request_context_service import request_context_service
from atrium.serve.serve_context import serve_context


def test_a_single_query_cap_per_pass(monkeypatch):
    model = CrossEncoder()
    model._tokenizer = _tokenizer()
    model._query_tokenizer = _tokenizer()
    calls = []

    class Session:
        def run(self, *args):
            return [np.asarray([1.0])]

    model._session = Session()

    def prepare(tokenizer, query, limit):
        calls.append(query)
        return query

    monkeypatch.setattr("atrium.rerank.cross_encoder.cap_query_tokens", prepare)
    for query in ("a", "b"):
        scores = score_until_deadline(model, query, _HITS, time.monotonic() + 1)
        assert len(scores) == len(_HITS)
    assert calls == ["a", "b"]


def test_dense_only_preserves_the_top_hits_at_the_requested_depth(corpus, monkeypatch):
    connection, *_ = corpus
    depths = []

    def dense(connection, vector, limit, **kwargs):
        depths.append(limit)
        return _HITS[:limit]

    monkeypatch.setattr("atrium.context.context_hits.vector_presence", lambda *a, **kw: True)
    monkeypatch.setattr("atrium.context.context_hits.dense_hits", dense)
    monkeypatch.setattr("atrium.context.context_hits.lexical_hits", lambda *a, **kw: [])
    for lane in ["dense", "auto"]:
        assert context_hits(connection, "a", 2, lane, FakeEmbedder(), curated=True) == _HITS[:2]
    assert depths == [2, 60]


def test_warming_service_does_not_send_clients_to_a_cold_scan(corpus, monkeypatch):
    _, _, state, index = corpus
    with tempfile.TemporaryDirectory(dir="/tmp") as short:
        path = Path(short) / "resident.sock"
        monkeypatch.setattr("atrium.serve.serve_context.context_socket_path", lambda _: path)
        monkeypatch.setattr("atrium.serve.serve_context.watch_dense_generation", lambda *_: None)
        monkeypatch.setattr(ContextServer, "serve_forever", lambda server: None)

        def prepare(self):
            try:
                reply = request_context_service(path, {}, 0.05)
            except TimeoutError:
                return
            assert reply is not None and "error" not in reply

        monkeypatch.setattr("atrium.serve.serve_context.DenseMatrixHolder.prepare", prepare)
        monkeypatch.setattr("atrium.serve.serve_context.LazyEmbedder.embed", lambda *_: None)
        monkeypatch.setattr("atrium.serve.serve_context.CrossEncoder.score", lambda *_: [])
        assert serve_context(index, state) == 0
