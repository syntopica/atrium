"""Classify losses before final selection."""

from atrium.retrieve.hit import Hit


def candidate_loss(
    key: str, history: list[Hit], notes: list[Hit], links: list[tuple[Hit, str]]
) -> str:
    """Check direct and linked candidates before the score floor."""
    if any(hit.record_id == key for hit in history + notes):
        return "rerank_floor"
    if any(hit.record_id == key for hit, _ in links):
        return "parent_filtered"
    return "absent_candidate"
