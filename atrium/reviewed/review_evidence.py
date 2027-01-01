"""Validate every citation of a single applicable review."""

import sqlite3
from datetime import datetime
from typing import Any

from atrium.reviewed.cited_span import cited_span
from atrium.reviewed.select_review import select_review


def review_evidence(
    db: sqlite3.Connection, project: str, kind: str, entries: list[dict[str, Any]], now: datetime
) -> dict[str, Any] | None:
    """Resolve the same admitted evidence for discovery and direct reads."""
    item = select_review(entries, project, kind, now)
    if item is None:
        return None
    fields = ("choice",) if kind == "preference" else ("success", "failure", "check")
    if "stop" in item:
        fields = (*fields, "stop")
    spans = {key: cited_span(db, item[key], item["project"], kind) for key in fields}
    if kind == "procedure" and spans["success"]["text"].strip() == spans["failure"]["text"].strip():
        return None
    if "stop" in spans and any(spans["stop"] == spans[k] for k in ("success", "failure", "check")):
        raise ValueError
    return {
        "scope": "global" if item["project"] == "*" else "project",
        "kind": kind,
        "evidence": spans,
    }
