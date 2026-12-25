"""The saved vectors, and a save a crash left half done, go with removed records."""

import pytest
from engine_server import filled
from fake_models import install_fake_models

from atrium.server.apply_reviews import apply_reviews
from atrium.server.engine import Engine
from atrium.server.rebuild_index import rebuild_index
from atrium.server.remove_unwanted import remove_unwanted
from atrium.server.server_settings import ServerSettings

SETTINGS = ServerSettings("1" * 32, "http://127.0.0.1:1", 1, None)


@pytest.fixture(autouse=True)
def reranker(monkeypatch):
    return install_fake_models(monkeypatch)


@pytest.mark.parametrize(
    "clean",
    [lambda data: Engine(data, SETTINGS), remove_unwanted, rebuild_index, apply_reviews],
    ids=["start", "remove_unwanted", "rebuild_index", "apply_reviews"],
)
def test_no_copy_of_the_vectors_stays(tmp_path, clean, monkeypatch):
    # A start saves a fresh matrix after it removed the old files.
    monkeypatch.setattr(
        "atrium.serve.dense_matrix_holder.DenseMatrixHolder.prepare", lambda _: None
    )
    data = filled(tmp_path / "data")
    saved = [data / "dense-matrix.npz", data / "dense-matrix.npz.partial"]
    for path in saved:
        path.write_bytes(b"old vectors")
    clean(data)
    assert not [path for path in saved if path.exists()]
