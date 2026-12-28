"""Measure multi-source completion separately from single-passage relevance."""

from collections.abc import Sequence, Set


def evidence_rank(passages: Sequence[str], alternatives: Sequence[Set[str]]) -> int | None:
    """Return the first prefix within eight passages containing a complete proof.

    Each alternative is a nonempty set of independently judged excerpt IDs.
    Use an empty list for a negative control and track false positives separately.
    """
    if any(not proof for proof in alternatives):
        raise ValueError("an empty set cannot establish an answer")
    seen = set()
    for rank, passage in enumerate(passages[:8], 1):
        seen.add(passage)
        if any(proof <= seen for proof in alternatives):
            return rank
    return None
