"""Split isolation keys."""

from benchmarks.feedback.reviewed_case import ReviewedCase


def exposures(row: ReviewedCase) -> set[tuple[str, str]]:
    """Include unretrieved evidence and every retrieved distractor."""
    return (
        {("project", row["project"])}
        | {("passage", key) for key in row["lineages"]}
        | {("lineage", key) for key in row["lineages"].values()}
    )
