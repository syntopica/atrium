"""Expose at most one displaced conversation without changing the original page."""

import sqlite3
from typing import Any

from atrium.context.annotate_hosts import annotate_hosts
from atrium.context.render_evidence import render_evidence
from atrium.context.sanitize_context_response import sanitize_context_response
from atrium.retrieve.hit import Hit


def history_supplement(
    connection: sqlite3.Connection | None, hit: Hit | None, query: str, budget: int
) -> dict[str, Any]:
    """Apply the usual redaction and provenance rules within a separate explicit budget."""
    if hit is not None and hit.role not in {"user", "assistant", "episode", "synthesis"}:
        hit = None
    items = [render_evidence(hit, query, budget, "history", None)] if hit is not None else []
    if items and connection is not None:
        annotate_hosts(connection, items)
    return sanitize_context_response({"evidence": items, "max_chars": budget, "text_chars": 0})
