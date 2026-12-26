"""A vector is stored only for the text it was computed from."""

from contextlib import closing

import numpy as np
from load_test_sql import load_test_sql

from atrium.commands.run_embed import run_embed
from atrium.record import Record
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation


def _write(index, text):
    record = Record("r", "r", "c", "same-sha", "fixture", "synthesis", text, None, None, None, 0)
    with closing(open_store(index)) as connection, connection:
        write_conversation(connection, "c", [record])


def test_text_rewritten_under_one_sha_during_inference_gets_no_vector(tmp_path, monkeypatch):
    index = tmp_path / "index.sqlite3"
    _write(index, "old text")

    class _Embedder:
        def __init__(self, batch):
            pass

        def embed(self, texts):
            _write(index, "new text")
            return np.ones((len(texts), 2), dtype=np.float32)

    monkeypatch.setattr("atrium.embed.embedder.Embedder", _Embedder)
    monkeypatch.setattr("atrium.embed.model_is_cached.model_is_cached", lambda: True)
    assert run_embed(index) == 0
    with closing(open_store(index, read_only=True)) as connection:
        assert connection.execute(load_test_sql("count_vectors")).fetchone()[0] == 0
