"""Find the valid prefix of a previous candidate embedding pass."""

import json
from pathlib import Path

import numpy as np


def embedded_prefix(ids_path: Path, ids: list[str], matrix: np.memmap, chunk_size: int) -> int:
    """Stop at a changed ID, a partial checkpoint or a legacy preallocated zero row."""
    if not ids_path.is_file():
        return 0
    count = 0
    with ids_path.open("rb") as handle:
        for expected, line in zip(ids, handle, strict=False):
            try:
                if not line.endswith(b"\n") or json.loads(line) != expected:
                    break
            except (ValueError, UnicodeError):
                break
            count += 1
    for start in range(0, count, chunk_size):
        rows = matrix[start : min(start + chunk_size, count)]
        invalid = np.flatnonzero(~np.isfinite(rows).all(axis=1) | ~rows.any(axis=1))
        if invalid.size:
            return start + int(invalid[0])
    return count
