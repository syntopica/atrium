"""Recompute the public eight-position regression without fitting a policy."""

import csv
import json
from pathlib import Path
from statistics import fmean


def regression(path: Path | None = None) -> dict[str, object]:
    """Pool the three timed arms against independent passage requirements."""
    path = path or (
        Path(__file__).resolve().parents[2] / "docs/evaluations/2026-12-28-retrieval-validation.csv"
    )
    arms: dict[str, dict[str, list[str]]] = {key: {} for key in ("words", "dense", "fused")}
    gold: dict[str, set[str]] = {}
    questions, absent, depth = 28, 5, 8
    with path.open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if row["run"] != "timed" or row["arm"] not in arms:
                continue
            arm = arms[row["arm"]]
            question = row["question"]
            required = set(row["required_passages"].split())
            if question in arm or gold.setdefault(question, required) != required:
                raise ValueError("Duplicate or inconsistent question")
            order = row["passage_order"].split()
            if len(order) > depth or len(order) != int(row["returned"]):
                raise ValueError("Invalid recorded depth")
            if len(required) != int(row["required"]):
                raise ValueError("Inconsistent required passage count")
            arm[question] = order
    positives = {key: items for key, items in gold.items() if items}
    if len(gold) != questions or len(gold) - len(positives) != absent:
        raise ValueError("Expected 28 questions including five absent answers")
    report: dict[str, object] = {"answerable": len(positives)}
    for name, orders in arms.items():
        if orders.keys() != gold.keys():
            raise ValueError("Unpaired arm")
        report[name] = {
            "complete": sum(items.issubset(orders[key]) for key, items in positives.items()),
            "first_mrr": fmean(
                max((1 / i for i, item in enumerate(orders[key], 1) if item in items), default=0.0)
                for key, items in positives.items()
            ),
            "empty_absent": sum(not orders[key] for key in gold if key not in positives),
        }
    missing = {
        key: sorted(items.difference(*(arm[key] for arm in arms.values())))
        for key, items in positives.items()
    }
    report["pooled_complete"] = sum(not items for items in missing.values())
    report["pooled_misses"] = {key: items for key, items in missing.items() if items}
    return report


if __name__ == "__main__":
    print(json.dumps(regression()))
