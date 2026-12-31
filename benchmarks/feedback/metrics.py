"""Binary relevance metrics for a single frozen ranking."""

from math import log2

from benchmarks.feedback.reviewed_case import ReviewedCase


def metrics(order: list[str], case: ReviewedCase, ms: float) -> dict[str, float]:
    """Keep abstention on unanswerables separate from rank metrics."""
    required = set(case["required"])
    ranks = [i for i, item in enumerate(order[:10], 1) if item in required]
    result: dict[str, float] = {
        "stale_first": int(bool(order) and order[0] in case["stale"]),
        "p95_ms": ms,
    }
    if not required:
        return result | {"abstention": int(not order)}
    ideal = sum(1 / log2(i + 2) for i in range(min(10, len(required))))
    return result | {
        "recall": len(ranks) / len(required),
        "mrr": 1 / ranks[0] if ranks else 0,
        "ndcg": sum(1 / log2(i + 1) for i in ranks) / ideal,
    }
