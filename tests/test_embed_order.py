"""Texts of like length share a batch, and each vector returns to its own text."""

import numpy as np

from atrium.embed.embedder import Embedder


def test_like_lengths_share_a_batch_and_vectors_keep_the_input_order(monkeypatch):
    batches: list[list[int]] = []

    def forward(_self, texts):
        batches.append([len(text) for text in texts])
        rows = np.zeros((len(texts), 384), dtype=np.float32)
        rows[:, 0] = [len(text) for text in texts]
        rows[:, 1] = 1.0
        return rows

    monkeypatch.setattr(Embedder, "_lazy_load", lambda _self: None)
    monkeypatch.setattr(Embedder, "_forward", forward)
    # Long and short texts alternate, over two full batches and a rest.
    lengths = [
        length for pair in zip(range(1, 36), range(1000, 1035), strict=True) for length in pair
    ]

    matrix = Embedder().embed(["x" * length for length in lengths])

    assert [length for batch in batches for length in batch] == sorted(lengths)
    np.testing.assert_allclose(matrix[:, 0] / matrix[:, 1], lengths, rtol=1e-4)
