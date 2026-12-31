"""Check a reviewed case before partitioning."""

from math import isfinite

from benchmarks.feedback.identifiers import identifiers
from benchmarks.feedback.reviewed_case import ReviewedCase


def validate_case(case: ReviewedCase) -> None:
    """Require complete provenance and measured paired timings."""
    if set(case) != ReviewedCase.__required_keys__:
        raise ValueError("Unexpected or missing fields")
    for key in ("project", "question", "session", "language", "intent"):
        identifiers([case[key]])
    order = identifiers(case["order"])
    required = identifiers(case["required"])
    stale = identifiers(case["stale"])
    if required & stale or not stale <= order:
        raise ValueError("Inconsistent stale labels")
    if set(case["lineages"].keys()) != required | order:
        raise ValueError("Missing or extraneous lineage")
    for lineage in case["lineages"].values():
        identifiers([lineage])
    if set(case["kinds"].keys()) != order or not set(case["kinds"].values()) <= {
        "note",
        "conversation",
    }:
        raise ValueError("Invalid candidate kinds")
    for value in (case["baseline_ms"], case["shadow_ms"]):
        if type(value) not in (int, float) or not isfinite(value) or value < 0:
            raise ValueError("Invalid timing")
