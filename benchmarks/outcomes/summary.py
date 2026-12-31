"""Descriptive task outcomes with no per-record credit assignment."""

from collections import Counter
from typing import Any


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare ordered task results separately from memory use or citation."""
    rank = {"fail": 0, "partial": 1, "pass": 2}
    differences = [rank[row["memory"]["result"]] - rank[row["control"]["result"]] for row in rows]
    return {
        "pairs": len(rows),
        "wins": sum(d > 0 for d in differences),
        "losses": sum(d < 0 for d in differences),
        "ties": differences.count(0),
        "stale_actions": {
            arm: sum(row[arm]["stale"] for row in rows) for arm in ("control", "memory")
        },
        "elapsed_ms": {arm: sum(row[arm]["ms"] for row in rows) for arm in ("control", "memory")},
        "results": {
            arm: dict(Counter(row[arm]["result"] for row in rows)) for arm in ("control", "memory")
        },
    }
