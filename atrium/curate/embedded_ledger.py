"""Embed a whole candidate ledger to a memory-mapped matrix, resumably."""

import json
import time
from pathlib import Path

import numpy as np

from atrium.context.context_embedder import ContextEmbedder
from atrium.curate.candidate_texts import candidate_texts
from atrium.curate.embedded_prefix import embedded_prefix
from atrium.curate.embedded_row_digest import embedded_row_digest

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

    A mapped file starts at its final size, so only rows the checkpoint vouches
    for count as complete: a matching prefix of IDs, each with a digest of the
    model, text and vector bytes, written after the vectors were flushed.
    """
    pairs = list(candidate_texts(ledger))
    ids = [candidate_id for candidate_id, _ in pairs]
    rows = matrix_path.stat().st_size // (_DIM * 4) if matrix_path.exists() else 0
    if rows > len(ids):
        raise RuntimeError(
            f"{matrix_path} holds {rows} rows for a ledger of {len(ids)}; delete it to re-embed"
        )
    matrix = np.memmap(
        matrix_path, dtype=np.float32, mode="r+" if rows else "w+", shape=(len(ids), _DIM)
    )
    digests_path = ids_path.with_suffix(".digests")
    digests = embedded_prefix(ids_path, digests_path, pairs[:rows], matrix)
    done = len(digests)
    # Discard stale checkpoints before changing any rows they used to describe,
    # and the digests of rows an erasure dropped.
    ids_path.write_text("".join(json.dumps(item) + "\n" for item in ids[:done]))
    digests_path.write_text("".join(item + "\n" for item in digests))
    if done == len(ids):
        return matrix, ids
    started = time.monotonic()
    for start in range(done, len(ids), _CHUNK):
        chunk = pairs[start : start + _CHUNK]
        matrix[start : start + len(chunk)] = embedder.embed([text for _, text in chunk])
        matrix.flush()
        with digests_path.open("a", encoding="utf-8") as handle:
            for offset, (candidate_id, text) in enumerate(chunk, start):
                handle.write(embedded_row_digest(candidate_id, text, matrix[offset]) + "\n")
        with ids_path.open("a", encoding="utf-8") as handle:
            for candidate_id, _ in chunk:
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
