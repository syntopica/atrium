"""Fit an attribute preference on the training partition."""

from collections import Counter

from benchmarks.feedback.reviewed_case import ReviewedCase


def preference(training: list[ReviewedCase]) -> str | None:
    """Count one vote per kind present among retrieved required passages per case."""
    votes: Counter[str] = Counter()
    for case in training:
        votes.update({case["kinds"][item] for item in case["order"] if item in case["required"]})
    if votes["note"] == votes["conversation"]:
        return None
    return votes.most_common(1)[0][0]
