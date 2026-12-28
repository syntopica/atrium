"""Reusable ranking work for one question against one resident matrix."""

import numpy as np

from atrium.context.dense_matrix import DenseMatrix
from atrium.context.dense_matrix_scope import dense_matrix_scope


class DenseRequest:
    """Keep row indices and raw products local to one retrieval, never live records."""

    def __init__(self, matrix: DenseMatrix) -> None:
        self.matrix = matrix
        self._rows: dict[tuple[bool, str | None], np.ndarray] = {}
        self._last: tuple[tuple[str, tuple[int, ...], bytes], np.ndarray] | None = None

    def rows(self, *, curated: bool, workspace: str | None) -> np.ndarray:
        """Use the same scoped positions for routing, presence and ranking."""
        key = (curated, None if curated else workspace)
        if key not in self._rows:
            mask = dense_matrix_scope(self.matrix, curated=curated, workspace=workspace)
            self._rows[key] = np.flatnonzero(mask)
        return self._rows[key]

    def scores(self, vector: np.ndarray) -> np.ndarray:
        """Reuse only an identical query, even if the embedder overwrites its output."""
        query = np.asarray(vector)
        key = (query.dtype.str, query.shape, query.tobytes())
        if self._last is None or self._last[0] != key:
            # Copying the rows in scope took 1.2 to 3 s a question on the memory
            # server. Scoring the whole matrix took 10 ms and serves both passes.
            self._last = (key, self.matrix.vectors @ np.asarray(query, dtype=np.float32))
        return self._last[1]
