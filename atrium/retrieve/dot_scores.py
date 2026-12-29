"""Score stored vectors against a query independently of where each row sits."""

import numpy as np


def dot_scores(vectors: np.ndarray, query: np.ndarray) -> np.ndarray:
    """Return one dot product per row of ``vectors``.

    Not ``vectors @ query``: BLAS scored one vector differently by its position
    in the array (up to 8e-6 over 384 dimensions, 2026-12-29), so ties and the
    table and matrix paths ordered by noise.
    """
    scores: np.ndarray = np.einsum("ij,j->i", vectors, query)
    return scores
