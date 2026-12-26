"""Find the valid prefix of a previous candidate embedding pass."""

import json
from pathlib import Path

import numpy as np

from atrium.curate.embedded_row_digest import embedded_row_digest


def embedded_prefix(
    ids_path: Path, digests_path: Path, rows: list[tuple[str, str]], matrix: np.memmap
) -> list[str]:
    """Return the digests of the leading rows still valid for ``rows`` of (id, text).

    Stops at a changed ID, a partial checkpoint, or a row whose model, text or
    vector bytes no longer match a digest. Digests are looked up as a set, so an
    erasure that drops rows keeps the later ones reusable.
    """
    if not ids_path.is_file() or not digests_path.is_file():
        return []
    known = set(digests_path.read_text(encoding="utf-8", errors="replace").split())
    valid: list[str] = []
    with ids_path.open("rb") as handle:
        for (candidate_id, text), line, vector in zip(rows, handle, matrix, strict=False):
            try:
                if not line.endswith(b"\n") or json.loads(line) != candidate_id:
                    break
            except (ValueError, UnicodeError):
                break
            digest = embedded_row_digest(candidate_id, text, vector)
            if digest not in known or not np.isfinite(vector).all() or not vector.any():
                break
            valid.append(digest)
    return valid
