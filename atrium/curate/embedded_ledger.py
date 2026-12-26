"""Embed a whole candidate ledger to a memory-mapped matrix, resumably."""

import json
import time
from pathlib import Path

import numpy as np

from atrium.context.context_embedder import ContextEmbedder
from atrium.curate.candidate_texts import candidate_texts
from atrium.curate.embedded_prefix import embedded_prefix

_DIM = 384
# One chunk is one flush of the memmap and one progress line. 2,000 texts is
# about 35 s of CPU on this machine, small enough that a killed run loses
# little and large enough that the flushes are not the cost.
_CHUNK = 2_000


def embedded_ledger(
    ledger: Path, matrix_path: Path, ids_path: Path, embedder: ContextEmbedder
) -> tuple[np.memmap, list[str]]:
    """Return the ledger's vectors and ids, embedding whatever is missing.

    The matrix is a memmap rather than an array: 288,844 claims at 384 float32
    dimensions are 444 MB, which fits in memory but not beside a chunked
    similarity scan that wants the rest of it.

    A mapped file starts at its final size. Only a matching prefix of IDs
    written after flushing the corresponding vectors counts as complete.
    """
    ids = [candidate_id for candidate_id, _ in candidate_texts(ledger)]
    rows = matrix_path.stat().st_size // (_DIM * 4) if matrix_path.exists() else 0
    if rows > len(ids):
        raise RuntimeError(
            f"{matrix_path} holds {rows} rows for a ledger of {len(ids)}; delete it to re-embed"
        )
    matrix = np.memmap(
        matrix_path, dtype=np.float32, mode="r+" if rows else "w+", shape=(len(ids), _DIM)
    )
    done = embedded_prefix(ids_path, ids[:rows], matrix, _CHUNK)
    if done == len(ids):
        return matrix, ids
    # Discard stale IDs before changing any rows they used to describe.
    ids_path.write_text("".join(json.dumps(item) + "\n" for item in ids[:done]))
    started = time.monotonic()
    texts = [text for _, text in candidate_texts(ledger)]
    for start in range(done, len(ids), _CHUNK):
        chunk = texts[start : start + _CHUNK]
        matrix[start : start + len(chunk)] = embedder.embed(chunk)
        matrix.flush()
        with ids_path.open("a", encoding="utf-8") as handle:
            for candidate_id in ids[start : start + len(chunk)]:
                handle.write(json.dumps(candidate_id) + "\n")
        elapsed = time.monotonic() - started
        rate = (start + len(chunk) - done) / max(elapsed, 1e-9)
        remaining = (len(ids) - start - len(chunk)) / max(rate, 1e-9)
        print(
            f"  embedded {start + len(chunk):,}/{len(ids):,}"
            f" at {rate:,.0f}/s, {remaining / 60:,.0f} min left",
            flush=True,
        )
    return matrix, ids
