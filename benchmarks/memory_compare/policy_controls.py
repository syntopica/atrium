"""Validate the independently specified project and known-negative controls."""

import json
from pathlib import Path

from atrium.session.redact_sensitive_text import redact_sensitive_text


def policy_controls(path: Path, size: int) -> list[dict]:
    """Require one control per question. A pool without a hit proves nothing."""
    rows = json.loads(path.read_text())
    if not isinstance(rows, list) or len(rows) != size:
        raise ValueError("one control per frozen question required")
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"workspace", "negative"}:
            raise ValueError("expected workspace and negative fields")
        scope = row["workspace"]
        if scope is not None and (
            not isinstance(scope, str) or not scope.strip() or redact_sensitive_text(scope) != scope
        ):
            raise ValueError("expected a safe workspace or explicit null")
        if type(row["negative"]) is not bool:
            raise ValueError("negative must be boolean")
    if not any(row["negative"] for row in rows) or all(row["negative"] for row in rows):
        raise ValueError("include both known negatives and positive questions")
    return rows
