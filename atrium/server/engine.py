"""The models and the matrix one running server answers with."""

import sys
import threading
import time
from pathlib import Path

from atrium.context.lazy_embedder import LazyEmbedder
from atrium.embed.query_embedder import query_embedder
from atrium.rerank.cross_encoder import CrossEncoder
from atrium.serve.dense_matrix_file import dense_matrix_file
from atrium.serve.dense_matrix_holder import DenseMatrixHolder
from atrium.serve.live_dense_generation import live_dense_generation
from atrium.serve.watch_dense_generation import watch_dense_generation
from atrium.server.drop_dense_matrix import drop_dense_matrix
from atrium.server.server_settings import ServerSettings
from atrium.server.turn_lock import TurnLock


class Engine:
    """``holder``, ``embedder`` and ``reranker`` are None on a words-only server."""

    def __init__(self, data: Path, settings: ServerSettings) -> None:
        """Load and warm everything a question needs.

        Raises:
            ValueError: the embedding model does not load.
        """
        self.index = data / "index.sqlite3"
        self.words_only = settings.words_only
        # One model run at a time: questions and the embedding of received records.
        self.lock = TurnLock()
        self.holder: DenseMatrixHolder | None = None
        self.embedder: LazyEmbedder | None = None
        self.reranker: CrossEncoder | None = None
        # A saved matrix may belong to an index deleted since, at the same generation.
        drop_dense_matrix(data)
        if settings.words_only:
            return
        self.holder = DenseMatrixHolder(self.index, dense_matrix_file(data))
        if self.index.exists():
            try:
                self.holder.prepare()
            except Exception as error:
                print(f"atrium server: no matrix yet: {type(error).__name__}", file=sys.stderr)
        self.embedder = LazyEmbedder(query_embedder)
        try:
            self.embedder.embed(["warm-up"])
        except Exception as error:
            raise ValueError(
                f"the embedding model did not load ({type(error).__name__}); "
                "set words_only in server.json (`init --words-only`) to serve without models"
            ) from None
        try:
            loaded = CrossEncoder()
            loaded.score("warm-up", ["warm-up"], time.monotonic() + 60)
            self.reranker = loaded
        except Exception as error:
            print(f"atrium server: no reranker: {type(error).__name__}", file=sys.stderr)
        threading.Thread(
            target=watch_dense_generation, args=(self.index, self.holder, 60.0), daemon=True
        ).start()

    def refresh(self) -> None:
        """Rebuild the matrix in the background when the index moved past it."""
        if self.holder is None:
            return
        live = live_dense_generation(self.index)
        if live is not None:
            self.holder.refresh(live)

    def stop(self) -> None:
        """Wait for the model run in progress and let no other one start.

        A thread that Python ends inside the model's native code aborts the
        whole process (2026-12-27).
        """
        self.lock.__enter__()
