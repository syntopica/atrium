"""Aggregate independent task pairs from standard input."""

import json
import sys
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from benchmarks.outcomes.read_pairs import read_pairs
from benchmarks.outcomes.summary import summary


def evaluate(lines: Iterable[str]) -> dict[str, Any]:
    """Report only descriptive aggregates, using anonymous project ordinals."""
    rows = read_pairs(lines)
    report: dict[str, Any] = {"overall": summary(rows), "promotion_allowed": False}
    for key in ("language", "project", "first", "use", "cited", "relevance"):
        groups = defaultdict(list)
        for row in rows:
            groups[row[key]].append(row)
        report[key] = {
            str(i) if key == "project" else str(name).lower(): summary(group)
            for i, (name, group) in enumerate(groups.items(), 1)
        }
    return report


if __name__ == "__main__":
    try:
        print(json.dumps(evaluate(sys.stdin), sort_keys=True))
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        sys.exit("Invalid task pairs")
