"""The Unix-socket server that keeps the models and the matrix resident."""

import socketserver
from pathlib import Path
from typing import TYPE_CHECKING

from atrium.context.retirement_cache import RetirementCache
from atrium.serve.context_request_handler import ContextRequestHandler

if TYPE_CHECKING:
    from atrium.context.context_embedder import ContextEmbedder
    from atrium.context.context_reranker import ContextReranker
    from atrium.serve.dense_matrix_holder import DenseMatrixHolder


class ContextServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    """Serve each request in its own thread.

    A request abandoned by a client that timed out must not hold up the next
    prompt's request behind it.
    """

    daemon_threads = True
    request_queue_size = 128

    def __init__(  # noqa: PLR0913 -- trusted state and the shared engine components
        self,
        socket_path: Path,
        index: Path,
        holder: "DenseMatrixHolder",
        embedder: "ContextEmbedder",
        reranker: "ContextReranker | None" = None,
        *,
        state: Path | None = None,
    ) -> None:
        """Bind the socket; the caller owns its lifetime and permissions."""
        self.index = index
        self.retirements = RetirementCache()
        self.state = (state if state is not None else index.absolute().parent).resolve()
        self.holder = holder
        self.embedder = embedder
        self.reranker = reranker
        super().__init__(str(socket_path), ContextRequestHandler)
