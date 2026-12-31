"""Read disjoint experimental pairs."""

import json
from collections.abc import Iterable
from typing import Any

from benchmarks.feedback.unique_fields import unique_fields
from benchmarks.outcomes.validate_pair import validate_pair


def read_pairs(lines: Iterable[str]) -> list[dict[str, Any]]:
    """Reject repeated tasks, session reuse and malformed inputs."""
    rows = []
    tasks = set()
    sessions: set[str] = set()
    for line in lines:
        row = json.loads(line, object_pairs_hook=unique_fields)
        validate_pair(row)
        pair = {row["control"]["session"], row["memory"]["session"]}
        if (
            row["task"] in tasks
            or sessions.intersection(pair)
            or row["control"]["session"] == row["memory"]["session"]
        ):
            raise ValueError("Repeated task or session")
        tasks.add(row["task"])
        sessions.update(pair)
        rows.append(row)
    if not rows:
        raise ValueError("No pairs")
    return rows
