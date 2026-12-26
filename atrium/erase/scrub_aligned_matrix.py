"""Drop rows from a memory-mapped matrix and the id list aligned with it."""

import json
import os
from collections.abc import Collection
from pathlib import Path

import numpy as np

from atrium.erase.write_synced import write_synced

_DIM = 384


def scrub_aligned_matrix(
    ids_path: Path, matrix_path: Path, drop: Collection[str]
) -> tuple[int, list[Path]]:
    """Remove the rows whose id is in ``drop``; return rows removed and files discarded.

    ``candidate-ids.jsonl`` and ``candidates.f32`` are aligned row for row, and
    the embedder resumes by the matrix's row count, so both are rewritten
    together, matrix first. A pair whose alignment is in doubt -- half of it
    missing, an id list that does not parse, a torn row, two different row
    counts -- is not reconciled but discarded: it is a cache, and the embedder
    resuming over a misaligned pair would label vectors with the wrong
    candidates.
    """
    pair = (matrix_path, ids_path)
    present = [path for path in pair if path.is_file()]
    if not present:
        return 0, []
    ids: list[str] | None = None
    if len(present) == len(pair):
        try:
            lines = ids_path.read_text(encoding="utf-8").splitlines()
            ids = [json.loads(line) for line in lines if line]
        except ValueError:
            ids = None
    if ids is None or matrix_path.stat().st_size != len(ids) * _DIM * 4:
        for path in present:
            path.unlink()
        return 0, present
    rows = len(ids)
    keep = [i for i in range(rows) if ids[i] not in drop]
    if len(keep) == rows:
        return 0, []
    matrix = np.memmap(matrix_path, dtype=np.float32, mode="r", shape=(rows, _DIM))
    temporary = matrix_path.with_name(f".{matrix_path.name}.tmp-{os.getpid()}")
    write_synced(temporary, matrix[keep].tobytes())
    del matrix
    kept_ids = [ids[i] for i in keep]
    ids_temporary = ids_path.with_name(f".{ids_path.name}.tmp-{os.getpid()}")
    write_synced(ids_temporary, "".join(json.dumps(i) + "\n" for i in kept_ids).encode("utf-8"))
    temporary.replace(matrix_path)
    ids_temporary.replace(ids_path)
    return rows - len(keep), []
