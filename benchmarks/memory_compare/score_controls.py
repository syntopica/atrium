"""Separate false positives on known negatives from ordinary retrieval misses."""

from pathlib import Path

from benchmarks.memory_compare.paired_differences import paired_differences
from benchmarks.memory_compare.policy_controls import policy_controls


def score_controls(directory: Path, count: int, results: dict, good: dict) -> tuple[dict, dict]:
    """Report partial reranks and errors independently of successful abstentions."""
    rows = policy_controls(directory / "controls.json", count)
    negatives = {str(i) for i, row in enumerate(rows) if row["negative"]}
    if negatives.intersection(good):
        raise ValueError("a known negative received a positive judgment, review the controls")
    report = {}
    for name, calls in results.items():
        subset = [row for row in calls if row["id"] in negatives]
        report[name] = {
            "known_negatives": len(subset),
            "false_positives": sum(bool(row["record_ids"]) for row in subset),
            "negative_errors": sum(bool(row["error"]) for row in subset),
            "partial_reranks": sum("rerank_partial_fused_tail" in row["warnings"] for row in calls),
            "abstentions": sum(row.get("abstained") == "weak_evidence" for row in calls),
            "evidence_chars": sum(row["text_chars"] for row in calls),
        }
    positive = {
        name: [row for row in calls if row["id"] not in negatives]
        for name, calls in results.items()
    }
    return report, paired_differences(positive)
