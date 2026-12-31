"""Resolve a reviewed topic without guessing intent."""

from datetime import datetime
from typing import Any

from atrium.reviewed.review_window import review_window


def select_review(
    rows: list[dict[str, Any]], project: str, kind: str, now: datetime
) -> dict[str, Any] | None:
    """Prefer a unique local review and never inherit procedures."""
    fields = {"project", "observed", "effective", "expires", "withdrawn", "reviewed"}
    fields.update({"choice"} if kind == "preference" else {"success", "failure", "check"})
    active: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if (
            not isinstance(row, dict)
            or (set(row) != fields and (kind != "procedure" or set(row) != fields | {"stop"}))
            or not isinstance(row["project"], str)
            or not row["project"].strip()
        ):
            raise ValueError
        scope = row["project"]
        if scope in (project, "*") and review_window(row, now) != "inactive":
            active.setdefault(scope, []).append(row)
    candidates = active.get(project, active.get("*", []) if kind == "preference" else [])
    if len(candidates) != 1:
        return None
    item = candidates[0]
    return item if item["reviewed"] is True and review_window(item, now) == "active" else None
