"""Conservative uncertainty for paired recall."""

from collections import Counter
from math import log, sqrt

from benchmarks.feedback.reviewed_case import ReviewedCase


def recall_interval(rows: list[ReviewedCase], delta: float | None) -> list[float] | None:
    """Weight independent project clusters by their answerable question count."""
    counts = Counter(row["project"] for row in rows if row["required"])
    if delta is None or len(counts) <= 1:
        return None
    total = counts.total()
    width = sqrt(2 * log(40) * sum((n / total) ** 2 for n in counts.values()))
    return [max(-1.0, delta - width), min(1.0, delta + width)]
