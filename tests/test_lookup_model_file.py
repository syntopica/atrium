"""One question must not dequantize the whole token table to read a few rows of it."""

import json
from pathlib import Path

import numpy as np
import onnxruntime  # type: ignore[import-untyped]
import pytest

from atrium.embed.embedder import Embedder
from atrium.embed.lookup_model_file import lookup_model_file
from tests.lookup_model import lookup_model


def _run(path):
    session = onnxruntime.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    return session.run(None, {"ids": np.array([4, 0, 2], dtype=np.int64)})[0]


def _first_node_shape(tmp_path, path):
    """Return the output shape of the DequantizeLinear the runtime really ran."""
    options = onnxruntime.SessionOptions()
    options.enable_profiling = True
    options.profile_file_prefix = str(tmp_path / "profile")
    session = onnxruntime.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
    session.run(None, {"ids": np.array([4, 0, 2], dtype=np.int64)})
    events = json.loads(Path(session.end_profiling()).read_text())
    return next(
        event["args"]["output_type_shape"]
        for event in events
        if event.get("args", {}).get("op_name") == "DequantizeLinear"
    )


def test_only_the_looked_up_rows_are_dequantized_and_vectors_are_identical(tmp_path):
    original = tmp_path / "model.onnx"
    original.write_bytes(lookup_model())

    derived = Path(lookup_model_file(str(original)))

    assert derived != original
    assert derived.parent == original.parent
    assert original.read_bytes() == lookup_model()
    assert _first_node_shape(tmp_path, original) == [{"float": [5, 4]}]
    assert _first_node_shape(tmp_path, derived) == [{"float": [3, 4]}]
    np.testing.assert_array_equal(_run(derived), _run(original))


def test_the_derived_file_is_reused_and_rebuilt(tmp_path):
    original = tmp_path / "model.onnx"
    original.write_bytes(lookup_model())
    derived = Path(lookup_model_file(str(original)))
    good = derived.read_bytes()
    stamp = derived.stat().st_mtime_ns

    assert Path(lookup_model_file(str(original))).stat().st_mtime_ns == stamp
    derived.write_bytes(good[:7])
    assert Path(lookup_model_file(str(original))).read_bytes() == good
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted([original.name, derived.name])


@pytest.mark.parametrize("content", [lookup_model(scale_size=5), b"\xff\xff\xff"])
def test_a_graph_that_cannot_be_rewritten_is_loaded_as_it_is(tmp_path, content):
    original = tmp_path / "model.onnx"
    original.write_bytes(content)

    assert lookup_model_file(str(original)) == str(original)
    assert [path.name for path in tmp_path.iterdir()] == ["model.onnx"]


def test_the_embedder_opens_the_derived_model(tmp_path, monkeypatch):
    original = tmp_path / "model.onnx"
    original.write_bytes(lookup_model())
    opened = []

    class _RefusedError(Exception):
        pass

    def refuse(path, *arguments, **options):
        opened.append(path)
        raise _RefusedError

    monkeypatch.setattr(onnxruntime, "InferenceSession", refuse)
    monkeypatch.setattr(
        "atrium.embed.cached_model_file.cached_model_file", lambda *a, **k: str(original)
    )
    with pytest.raises(_RefusedError):
        Embedder().embed(["a"])
    assert opened == [str(tmp_path / "model.lookup.onnx")]


def test_an_unwritable_cache_keeps_the_original_and_says_so(tmp_path, caplog):
    original = tmp_path / "model.onnx"
    original.write_bytes(lookup_model())
    tmp_path.chmod(0o500)
    try:
        assert lookup_model_file(str(original)) == str(original)
    finally:
        tmp_path.chmod(0o700)
    assert "model.lookup.onnx not written: PermissionError" in caplog.text
