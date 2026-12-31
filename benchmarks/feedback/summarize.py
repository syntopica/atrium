"""Aggregate one side of a paired comparison."""

from math import ceil
from statistics import fmean


def summarize(rows: list[dict[str, float]]) -> dict[str, float | None]:
    """Return null for metrics with no eligible cases."""
    result: dict[str, float | None] = {}
    for name in ("recall", "mrr", "ndcg", "abstention", "stale_first", "p95_ms"):
        values = [row[name] for row in rows if name in row]
        if name == "p95_ms":
            result[name] = sorted(values)[ceil(0.95 * len(values)) - 1]
        else:
            result[name] = fmean(values) if values else None
    return result
