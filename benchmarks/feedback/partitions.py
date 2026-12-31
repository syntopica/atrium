"""Reject contamination between training evidence and later questions."""

from benchmarks.feedback.exposures import exposures
from benchmarks.feedback.instant import instant
from benchmarks.feedback.reviewed_case import ReviewedCase


def partitions(rows: list[ReviewedCase]) -> tuple[list[ReviewedCase], list[ReviewedCase]]:
    """Check all exposures including independent discoveries and nonrelevant hits."""
    splits: dict[str, list[ReviewedCase]] = {"train": [], "test": []}
    for key in ("question", "session"):
        if len({row[key] for row in rows}) != len(rows):
            raise ValueError("Repeated question or correlated session")
    for row in rows:
        if instant(row["asked"]) > instant(row["reviewed"]):
            raise ValueError("Review precedes question")
        splits[row["split"]].append(row)
    train, test = splits["train"], splits["test"]
    if not train or not test:
        raise ValueError("Both verified partitions required")
    if max(instant(row["reviewed"]) for row in train) >= min(instant(row["asked"]) for row in test):
        raise ValueError("Overlapping chronology")
    seen = {key for row in train for key in exposures(row)}
    if any(seen & exposures(row) for row in test):
        raise ValueError("Overlapping project, passage or source lineage")
    return train, test
