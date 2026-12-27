"""An embedder and a reranker that compute from the words alone."""

import hashlib
import threading
import time

import numpy as np


def word_vectors(texts):
    matrix = np.zeros((len(texts), 384), dtype=np.float32)
    for row, text in enumerate(texts):
        matrix[row, 0] = 1
        for word in text.lower().split():
            matrix[row, hashlib.sha256(word.encode()).digest()[0]] += 1
    return matrix / np.linalg.norm(matrix, axis=1)[:, None]


class FakeEmbedder:
    built = 0

    def __init__(self, prefix="", *, batch=False):
        FakeEmbedder.built += 1

    def embed(self, texts):
        return word_vectors(texts)


class FakeReranker:
    """Counts who is inside; ``gate`` cleared holds every question there."""

    def __init__(self):
        self.gate = threading.Event()
        self.gate.set()
        self.inside = self.most = self.questions = 0
        self.deadline = 0.0
        self._lock = threading.Lock()

    def score(self, query, texts, deadline):
        if query == "warm-up":
            return [0.0 for _ in texts]
        with self._lock:
            self.inside += 1
            self.questions += 1
            self.deadline = deadline
            self.most = max(self.most, self.inside)
        self.gate.wait(20)
        time.sleep(0.01)
        with self._lock:
            self.inside -= 1
        words = set(query.lower().split())
        return [float(len(words & set(text.lower().split()))) for text in texts]


def install_fake_models(monkeypatch):
    """Put the fakes where the server builds its models; return the reranker."""
    reranker = FakeReranker()
    monkeypatch.setattr("atrium.server.engine.query_embedder", FakeEmbedder)
    monkeypatch.setattr("atrium.server.engine.CrossEncoder", lambda: reranker)
    monkeypatch.setattr("atrium.server.embed_received.Embedder", FakeEmbedder)
    return reranker
