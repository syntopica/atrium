"""Save a dense matrix and keep the file only when the index still matches it."""

from collections.abc import Callable
from pathlib import Path

from atrium.context.dense_matrix import DenseMatrix
from atrium.context.partial_matrix_file import partial_matrix_file


def publish_current_matrix(
    matrix: DenseMatrix,
    cache: Path,
    save: Callable[[DenseMatrix, Path], None],
    live_generation: Callable[[], tuple[int, str] | None],
) -> bool:
    """Save ``matrix`` to ``cache`` and return whether the file stayed.

    An erasure can commit and remove the files while the save is in flight, so
    a failed save or a failed check takes the file back too.
    """
    current = False
    try:
        save(matrix, cache)
        current = live_generation() == matrix.generation
    finally:
        if not current:
            cache.unlink(missing_ok=True)
            partial_matrix_file(cache).unlink(missing_ok=True)
    return current
