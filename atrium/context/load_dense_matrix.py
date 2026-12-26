"""Read a saved dense matrix, refusing anything malformed."""

from pathlib import Path
from zipfile import BadZipFile

import numpy as np

from atrium.context.dense_matrix import DenseMatrix


def load_dense_matrix(path: Path) -> DenseMatrix | None:
    """Return the saved matrix, or None when it is missing or unreadable.

    ``allow_pickle`` stays off: the file holds plain arrays only, and a pickled
    object in a derived cache would be code run on load.
    """
    try:
        with np.load(path, allow_pickle=False) as saved:
            generation = int(saved["generation"])
            matrix = DenseMatrix(
                None if generation < 0 else (generation, str(saved["identity"])),
                saved["ids"],
                saved["roles"],
                saved["workspaces"],
                saved["vectors"],
            )
    except (OSError, ValueError, TypeError, KeyError, BadZipFile, EOFError):
        return None
    rows = len(matrix.ids) if matrix.ids.ndim == 1 else -1
    for names in (matrix.ids, matrix.roles, matrix.workspaces):
        # An empty index saves empty arrays of no particular string width.
        if names.shape != (rows,) or (rows and names.dtype.kind != "U"):
            return None
    vectors = matrix.vectors
    if (
        vectors.shape[:1] != (rows,)
        or vectors.ndim != len((rows, -1))
        or vectors.dtype != np.float32
    ):
        return None
    if not np.isfinite(vectors).all():
        return None
    return matrix
