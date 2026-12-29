"""A model cache the server cannot use is reported before `server start` meets it."""

import os
from pathlib import Path

import pytest

from atrium.embed.materialized_model_file import materialized_model_file
from atrium.embed.model_repo import MODEL_REPO
from atrium.rerank.reranker_repo import RERANKER_REPO
from atrium.server.check_host import check_host
from atrium.server.init_server import init_server
from atrium.server.server_settings import ServerSettings

pytestmark = pytest.mark.skipif(os.geteuid() == 0, reason="root ignores permission bits")

_EMBEDDER = ("onnx/model_quantized.onnx", "onnx/model_quantized.onnx_data", "tokenizer.json")
_RERANKER = ("onnx/model_quantized.onnx", "tokenizer.json")


@pytest.fixture
def cache(tmp_path, monkeypatch):
    """A synthetic Hugging Face cache laid out with symbolic links into blobs."""
    hub = tmp_path / "hub"
    for repo, names in ((MODEL_REPO, _EMBEDDER), (RERANKER_REPO, _RERANKER)):
        root = hub / f"models--{repo.replace('/', '--')}"
        (root / "refs").mkdir(parents=True)
        (root / "refs" / "main").write_text("c" * 40)
        (root / "blobs").mkdir()
        for index, name in enumerate(names):
            blob = root / "blobs" / str(index)
            blob.write_bytes(b"synthetic")
            link = root / "snapshots" / ("c" * 40) / name
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(blob)
    monkeypatch.setattr("huggingface_hub.constants.HF_HUB_CACHE", str(hub))
    monkeypatch.setattr("atrium.server.check_host.memory_limit", lambda: None)
    monkeypatch.setattr("atrium.server.check_host.measure_reranking", lambda: 30)
    yield hub
    for folder in hub.rglob("*"):
        if folder.is_dir() and not folder.is_symlink():
            folder.chmod(0o700)


def _server(tmp_path: Path, *, words_only: bool = False) -> Path:
    data = tmp_path / "server"
    url = "https://memory.example.org"
    init_server(data, ServerSettings("a" * 32, url, 8765, None, words_only=words_only))
    return data


def _onnx_folder(hub: Path, repo: str) -> Path:
    return hub / f"models--{repo.replace('/', '--')}" / "snapshots" / ("c" * 40) / "onnx"


def _snapshot(hub: Path) -> dict[Path, tuple[int, int, int]]:
    stats = {path: path.lstat() for path in hub.rglob("*")}
    return {path: (s.st_ino, s.st_mode, s.st_mtime_ns) for path, s in stats.items()}


def test_links_in_a_writable_cache_are_fine(tmp_path, cache):
    before = _snapshot(cache)
    assert check_host(_server(tmp_path))["warnings"] == []
    assert _snapshot(cache) == before


def test_links_in_a_read_only_cache_stop_the_start(tmp_path, cache):
    data = _server(tmp_path)
    _onnx_folder(cache, MODEL_REPO).chmod(0o500)
    before = _snapshot(cache)
    warnings = check_host(data)["warnings"]
    assert len(warnings) == 2
    assert all("server start would fail to load the embedding model" in one for one in warnings)
    assert "onnx/model_quantized.onnx_data" in warnings[1]
    assert _snapshot(cache) == before
    # What the start itself does with the same file.
    with pytest.raises(OSError):
        materialized_model_file(str(_onnx_folder(cache, MODEL_REPO) / "model_quantized.onnx"))


def test_real_files_and_reranker_links_need_no_write(tmp_path, cache):
    folder = _onnx_folder(cache, MODEL_REPO)
    for link in list(folder.iterdir()):
        blob = link.resolve()
        link.unlink()
        link.write_bytes(blob.read_bytes())
    folder.chmod(0o500)
    _onnx_folder(cache, RERANKER_REPO).chmod(0o500)
    assert check_host(_server(tmp_path))["warnings"] == []


def test_words_only_opens_no_model_at_start(tmp_path, cache):
    _onnx_folder(cache, MODEL_REPO).chmod(0o500)
    assert check_host(_server(tmp_path, words_only=True))["warnings"] == []


@pytest.mark.parametrize(
    ("repo", "outcome"),
    [
        (MODEL_REPO, "would fail to load the embedding model"),
        (RERANKER_REPO, "without the reranker"),
    ],
)
def test_an_unreadable_model_file_is_reported(tmp_path, cache, repo, outcome):
    blob = (_onnx_folder(cache, repo) / "model_quantized.onnx").resolve()
    blob.chmod(0)
    (warning,) = check_host(_server(tmp_path))["warnings"]
    assert outcome in warning
    assert "cannot read" in warning


@pytest.mark.parametrize("content", ["{broken", '{"unknown": 1}'])
def test_unusable_settings_do_not_hide_the_other_warnings(tmp_path, cache, content):
    data = _server(tmp_path)
    data.chmod(0o755)
    (data / "server.json").write_text(content)
    warnings = check_host(data)["warnings"]
    assert any("chmod 700" in one for one in warnings)
    assert any("server.json cannot be used" in one for one in warnings)
