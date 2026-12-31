"""Estimate additive conversation reach from saved paired selector outputs."""

import json
import sys
from pathlib import Path
from typing import Any

from benchmarks.feedback.unique_fields import unique_fields


def combined_history(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """Count only a single verified last-slot substitution as an extra read."""
    if not rows or len({row["n"] for row in rows}) != len(rows):
        raise ValueError("Missing or repeated question")
    report = {}
    depth = 8
    for name, cutoff in (("partial", 24), ("full", 999)):
        found = extras = gains = 0
        for row in rows:
            baseline = row[f"today-{cutoff}"]
            reserved = row[f"reserve-{cutoff}"]
            for arm in (baseline, reserved):
                ids = arm["ids"]
                if (
                    not isinstance(ids, list)
                    or len(ids) > depth
                    or len(set(ids)) != len(ids)
                    or len(arm["via"]) != len(ids)
                    or type(arm["rank"]) is not int
                    or not 0 <= arm["rank"] <= len(ids)
                ):
                    raise ValueError("Invalid selector result")
            found += int(baseline["rank"] > 0)
            if baseline["ids"] == reserved["ids"]:
                if baseline["rank"] != reserved["rank"] or baseline["via"] != reserved["via"]:
                    raise ValueError("Inconsistent labels")
                continue
            if (
                len(baseline["ids"]) != depth
                or baseline["ids"][:-1] != reserved["ids"][:-1]
                or baseline["via"][-2:] != ["link", "link"]
                or "history" in baseline["via"]
                or reserved["via"] != [*baseline["via"][:-1], "history"]
                or (
                    baseline["rank"] != reserved["rank"]
                    and {baseline["rank"], reserved["rank"]} != {0, depth}
                )
            ):
                raise ValueError("Unexpected change outside the final link slot")
            extras += 1
            gains += int(not baseline["rank"] and reserved["rank"] == depth)
        report[name] = {
            "questions": len(rows),
            "baseline": found,
            "extra_reads": extras,
            "gains": gains,
            "combined": found + gains,
        }
    return report


if __name__ == "__main__":
    try:
        directory = Path(sys.argv[1])
        cases = [
            row
            for i in range(3)
            for row in json.loads(
                (directory / f"policy{i}.json").read_bytes(), object_pairs_hook=unique_fields
            )
        ]
        print(json.dumps(combined_history(cases)))
    except (OSError, ValueError, TypeError, KeyError, IndexError, RecursionError):
        sys.exit("Invalid paired selector files")
