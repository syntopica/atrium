"""Compare identical cases under both rankings."""

from benchmarks.feedback.metrics import metrics
from benchmarks.feedback.recall_interval import recall_interval
from benchmarks.feedback.reviewed_case import ReviewedCase
from benchmarks.feedback.shadow import shadow
from benchmarks.feedback.summarize import summarize


def paired(rows: list[ReviewedCase], preferred: str | None) -> dict[str, object]:
    """Compute paired changes with explicit denominators."""
    baseline = summarize([metrics(row["order"], row, row["baseline_ms"]) for row in rows])
    adjusted = summarize(
        [
            metrics(shadow(row["order"], row["kinds"], preferred), row, row["shadow_ms"])
            for row in rows
        ]
    )
    delta = {
        key: other - value if value is not None and (other := adjusted[key]) is not None else None
        for key, value in baseline.items()
    }
    return {
        "n": len(rows),
        "answerable": sum(bool(row["required"]) for row in rows),
        "baseline": baseline,
        "shadow": adjusted,
        "delta": delta,
        "recall_ci95": recall_interval(rows, delta["recall"]),
    }
