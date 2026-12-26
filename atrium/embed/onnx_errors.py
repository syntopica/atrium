"""Translate native runtime exceptions at the model boundary."""

from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def onnx_errors() -> Iterator[None]:
    """Treat native load and inference failures like other unavailable models."""
    try:
        yield
    except Exception as error:
        if not type(error).__module__.startswith("onnxruntime."):
            raise
        raise RuntimeError(f"ONNX model unavailable: {type(error).__name__}") from error
