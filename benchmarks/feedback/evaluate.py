"""Replay a private reviewed JSONL without contacting any retrieval service."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from benchmarks.feedback.paired import paired
from benchmarks.feedback.partitions import partitions
from benchmarks.feedback.preference import preference
from benchmarks.feedback.read_cases import read_cases
from benchmarks.feedback.reviewed_case import ReviewedCase


def evaluate(path: Path) -> dict[str, object]:
    """Fit once on the earlier partition and report only held-out performance."""
    rows, ignored = read_cases(path)
    try:
        train, test = partitions(rows)
    except (ValueError, KeyError, TypeError, OverflowError):
        raise ValueError("Invalid or contaminated partitions") from None
    preferred = preference(train)
    report: dict[str, object] = {
        "train_n": len(train),
        "ignored": ignored,
        "preferred": preferred,
        "overall": paired(test, preferred),
        "promotion_allowed": False,
    }
    for key in ("language", "intent", "project"):
        groups: dict[str, list[ReviewedCase]] = defaultdict(list)
        for row in test:
            groups[row[key]].append(row)
        report[key] = {name: paired(group, preferred) for name, group in groups.items()}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    try:
        print(json.dumps(evaluate(parser.parse_args().cases), allow_nan=False))
    except (OSError, ValueError):
        parser.error("Cannot evaluate reviewed cases. Check schema and split isolation.")
