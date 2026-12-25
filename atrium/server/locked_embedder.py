"""An embedder that holds a lock only while the model runs."""

from contextlib import AbstractContextManager
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np

    from atrium.context.context_embedder import ContextEmbedder


class LockedEmbedder:
    """``embedder`` behind ``lock``: it keeps its last call and is not thread-safe."""

    def __init__(self, embedder: "ContextEmbedder", lock: AbstractContextManager[object]) -> None:
        """Wrap ``embedder``."""
        self.embedder = embedder
        self.lock = lock

    def embed(self, texts: list[str]) -> "np.ndarray":
        """Embed ``texts`` when no other model work runs."""
        with self.lock:
            return self.embedder.embed(texts)
