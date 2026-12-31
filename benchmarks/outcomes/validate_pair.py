"""Validate independent paired observations without accepting free text."""

import re
from typing import Any


def validate_pair(row: dict[str, Any]) -> None:
    """Require one matched task with independent verification and distinct sessions."""
    if set(row) != {
        "task",
        "project",
        "language",
        "verified",
        "first",
        "control",
        "memory",
        "use",
        "cited",
        "relevance",
    }:
        raise ValueError("Invalid pair fields")
    if (
        row["verified"] is not True
        or row["language"] not in ("es", "en")
        or row["first"] not in ("control", "memory")
    ):
        raise ValueError("Unverified or unbalanced input")
    if (
        type(row["cited"]) is not bool
        or row["use"] not in ("used", "unused", "unknown")
        or row["relevance"] not in ("helpful", "irrelevant", "outdated", "unknown")
    ):
        raise ValueError("Invalid observation")
    for arm in (row["control"], row["memory"]):
        if set(arm) != {"session", "result", "ms", "stale"} or arm["result"] not in (
            "fail",
            "partial",
            "pass",
        ):
            raise ValueError("Invalid task result")
        if type(arm["ms"]) is not int or arm["ms"] < 0 or type(arm["stale"]) is not bool:
            raise ValueError("Invalid measurements")
    for key in (row["task"], row["project"], row["control"]["session"], row["memory"]["session"]):
        if not re.fullmatch("[a-zA-Z0-9_-]{1,64}", key):
            raise ValueError("Invalid identifier")
