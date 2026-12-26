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


@pytest.mark.parametrize("stale", ["text", "vector", "legacy"])
def test_a_stale_row_restarts_from_itself(tmp_path, stale):
    args = (tmp_path / "ledger", tmp_path / "matrix", tmp_path / "ids")
    _write(args[0], list("123"))
    ledger.embedded_ledger(*args, _Vectors())
    texts = list("123")
    if stale == "text":
        texts[1] = "4"
        args[0].write_text(
            "".join(
                json.dumps({"candidate_id": i, "text": t}) + "\n"
                for i, t in zip("123", texts, strict=True)
            )
        )
    elif stale == "vector":
        matrix = np.memmap(args[1], dtype=np.float32, mode="r+", shape=(3, 384))
        matrix[1] = np.eye(384, dtype=np.float32)[7]
        matrix.flush()
    else:
        (tmp_path / "ids.digests").unlink()
    resumed = _Vectors()
    matrix, _ = ledger.embedded_ledger(*args, resumed)
    assert resumed.seen == (texts if stale == "legacy" else texts[1:])
    np.testing.assert_array_equal(matrix, _Vectors().embed(texts))
