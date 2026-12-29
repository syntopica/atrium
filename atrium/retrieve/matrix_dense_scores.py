"""Score the same vectors as the table, read from the resident matrix."""

import numpy as np

from atrium.context.dense_matrix import DenseMatrix
from atrium.retrieve.dot_scores import dot_scores


def matrix_dense_scores(
    matrix: DenseMatrix, query: np.ndarray, workspace: str | None
) -> tuple[np.ndarray, np.ndarray]:
    """Return the record ids in scope and their scores.

    The scope mirrors ``workspace_clause``, not ``dense_matrix_scope``: search
    ranks notes and synthesis together and takes the name as it is written. The
    whole matrix is scored because copying the rows in scope costs far more.
    """
    if not len(matrix.ids):
        return matrix.ids, np.zeros(0, dtype=np.float32)
    scores = dot_scores(matrix.vectors, query)
    if workspace is None:
        return matrix.ids, scores
    inside = (matrix.workspaces == workspace) | np.char.startswith(
        matrix.workspaces, workspace + "/"
    )
    return matrix.ids[inside], scores[inside]
