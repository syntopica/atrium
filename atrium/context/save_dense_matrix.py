"""Write a dense matrix beside the index so a restart need not rebuild it."""

import os
from pathlib import Path

import numpy as np

from atrium.context.dense_matrix import DenseMatrix
from atrium.context.partial_matrix_file import partial_matrix_file


def save_dense_matrix(matrix: DenseMatrix, path: Path) -> None:
    """Publish atomically: readers see the old file or the complete new one.

    The file is derived and per machine, like the index it copies: never sync
    it, rebuild it.
    """
    partial = partial_matrix_file(path)
    # Owner only, whatever the umask: a server keeps the vectors of memories here.
    partial.unlink(missing_ok=True)
    with open(partial, "wb", opener=lambda name, flags: os.open(name, flags, 0o600)) as handle:
        np.savez(
            handle,
            generation=np.array(-1 if matrix.generation is None else matrix.generation[0]),
            identity=np.array("" if matrix.generation is None else matrix.generation[1]),
            ids=matrix.ids,
            roles=matrix.roles,
            workspaces=matrix.workspaces,
            vectors=matrix.vectors,
        )
        handle.flush()
        os.fsync(handle.fileno())
    partial.replace(path)
