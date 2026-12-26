"""Remove from the curation stores everything built from erased conversations."""

from collections.abc import Collection
from pathlib import Path
from typing import Any

from atrium.erase.scrub_aligned_matrix import scrub_aligned_matrix
from atrium.erase.scrub_jsonl import scrub_jsonl
from atrium.erase.scrub_proposal_runs import scrub_proposal_runs

_IDS = "candidate-ids.jsonl"
_MATRIX = "candidates.f32"
_PROPOSALS = "proposals"
# Computed from the matrix, so they go when it cannot be trusted.
_FROM_MATRIX = ("pairs.jsonl", "clusters.jsonl", "contradictions.jsonl", "relations.jsonl")


def scrub_curation(
    curation: Path, needles: Collection[str], unreadable: Collection[Path] = ()
) -> dict[str, Any]:
    """Drop affected rows from every JSONL store, delete affected other files.

    Every curation output is disposable derived state, and each later stage
    keys on candidate ids, so a line or file naming a needle -- an affected
    candidate, an erased conversation, or the job key or episode of an erased
    record -- goes. The embedded matrix loses the rows of the affected
    candidates and is rewritten with its id list so the two stay aligned.
    An ``unreadable`` ledger, or a matrix whose alignment is in doubt, is
    discarded with what was computed from it and named under ``discarded``.
    Returns counts for the report.
    """
    matrix_rows, discarded = scrub_aligned_matrix(curation / _IDS, curation / _MATRIX, needles)
    if unreadable or discarded:
        for path in (*unreadable, *(curation / name for name in (_IDS, _MATRIX, *_FROM_MATRIX))):
            if path.is_file():
                path.unlink()
                discarded.append(path)
    report: dict[str, Any] = {
        "matrix_rows": matrix_rows,
        "lines": 0,
        "files": 0,
        "proposal_runs": 0,
    }
    if discarded:
        report["discarded"] = sorted(path.name for path in discarded)
    if not curation.is_dir() or not needles:
        return report
    report["proposal_runs"] = scrub_proposal_runs(curation / _PROPOSALS, needles)
    for path in sorted(curation.rglob("*")):
        if (
            not path.is_file()
            or path.name in (_IDS, _MATRIX)
            or _PROPOSALS in path.relative_to(curation).parts
        ):
            continue
        if path.suffix == ".jsonl":
            report["lines"] += scrub_jsonl(path, needles)
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if any(needle in text for needle in needles):
            path.unlink()
            report["files"] += 1
    return report
