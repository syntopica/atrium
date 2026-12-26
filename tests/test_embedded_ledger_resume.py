"""Matrix rows are reusable only for the same flushed candidate prefix."""

import json

import numpy as np
import pytest

from atrium.curate import embedded_ledger as ledger


class _Vectors:
    def __init__(self):
        self.seen = []

    def embed(self, texts):
        self.seen.extend(texts)
        return np.eye(384, dtype=np.float32)[[int(text) for text in texts]]


def _write(path, ids):
    path.write_text("".join(json.dumps({"candidate_id": i, "text": i}) + "\n" for i in ids))


def test_a_killed_chunk_resumes_without_trusting_the_preallocated_tail(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "_CHUNK", 2)
    args = (tmp_path / "ledger", tmp_path / "matrix", tmp_path / "ids")
    texts = list("12345")
    _write(args[0], texts)

    class Interrupted(_Vectors):
        def embed(self, texts):
            if self.seen:
                raise RuntimeError("interrupted")
            return super().embed(texts)

    with pytest.raises(RuntimeError, match="interrupted"):
        ledger.embedded_ledger(*args, Interrupted())
    assert len(args[2].read_text().splitlines()) == 2
    resumed = _Vectors()
    matrix, ids = ledger.embedded_ledger(*args, resumed)
    assert resumed.seen == texts[2:]
    assert ids == texts
    np.testing.assert_array_equal(matrix, _Vectors().embed(texts))


def test_an_insert_in_the_middle_replaces_the_changed_suffix(tmp_path):
    args = (tmp_path / "ledger", tmp_path / "matrix", tmp_path / "ids")
    _write(args[0], list("135"))
    ledger.embedded_ledger(*args, _Vectors())
    texts = list("12345")
    _write(args[0], texts)
    resumed = _Vectors()
    matrix, ids = ledger.embedded_ledger(*args, resumed)
    assert resumed.seen == texts[1:]
    assert ids == texts
    np.testing.assert_array_equal(matrix, _Vectors().embed(texts))
