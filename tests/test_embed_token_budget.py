"""Long texts run a few at a time, and each vector still returns to its own text."""

from types import SimpleNamespace

import numpy as np

from atrium.embed.embedder import _MAX_BATCH_TOKENS, _MAX_LEN, Embedder


def test_a_batch_of_long_texts_is_split_and_a_batch_of_short_ones_is_not(monkeypatch):
    shapes: list[tuple[int, int]] = []

    def encode(texts):
        width = max(len(text) for text in texts)
        return [
            SimpleNamespace(
                ids=[1] * len(text) + [0] * (width - len(text)),
                attention_mask=[1] * len(text) + [0] * (width - len(text)),
            )
            for text in texts
        ]

    def run(_names, feed):
        mask = feed["attention_mask"]
        shapes.append(mask.shape)
        rows = np.zeros((len(mask), 768), dtype=np.float32)
        rows[:, 0] = mask.sum(axis=1)
        rows[:, 1] = 1.0
        return [rows]

    monkeypatch.setattr(Embedder, "_lazy_load", lambda _self: None)
    embedder = Embedder(prefix="")
    embedder._tokenizer = SimpleNamespace(encode_batch=encode)
    embedder._session = SimpleNamespace(run=run)
    embedder._output_index = 0
    lengths = [_MAX_LEN - position for position in range(32)] + list(range(1, 33))

    matrix = embedder.embed(["x" * length for length in lengths])

    assert all(rows * width <= _MAX_BATCH_TOKENS for rows, width in shapes)
    assert shapes[0] == (32, 32)
    assert sum(rows for rows, _ in shapes) == len(lengths)
    np.testing.assert_allclose(matrix[:, 0] / matrix[:, 1], lengths, rtol=1e-3)
