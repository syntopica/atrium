"""Where a dense matrix is written before it replaces the saved one."""

from pathlib import Path


def partial_matrix_file(path: Path) -> Path:
    """Place the half-written file beside ``path``."""
    return path.with_name(path.name + ".partial")
