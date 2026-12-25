"""Delete the saved vectors of a server folder."""

from pathlib import Path

from atrium.context.partial_matrix_file import partial_matrix_file
from atrium.serve.dense_matrix_file import dense_matrix_file


def drop_dense_matrix(data: Path) -> None:
    """Remove the saved matrix and what a save a crash interrupted left of one."""
    saved = dense_matrix_file(data)
    saved.unlink(missing_ok=True)
    partial_matrix_file(saved).unlink(missing_ok=True)
