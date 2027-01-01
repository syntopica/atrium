"""Discover applicable project reviews from one admitted directory page."""

import sqlite3
from datetime import UTC, datetime
from typing import Any

from atrium.reviewed.failure_match import failure_match
from atrium.reviewed.review_document import review_document
from atrium.reviewed.review_evidence import review_evidence
from atrium.reviewed.review_page import review_page
from atrium.session.redact_sensitive_text import redact_sensitive_text


def review_matches(
    db: sqlite3.Connection, project: str, directory: str, page: int, phrase: str | None = None
) -> dict[str, Any]:
    """Apply one observation time and keep private passage text out of every result."""
    if not project or project == "*":
        raise ValueError
    rows, result = review_page(db, directory, page)
    matches = []
    now = datetime.now(UTC)
    for key, text, path, revision in rows:
        try:
            data = review_document(text)
            kind, topic = data["kind"], data["topic"]
            if phrase is not None and kind != "procedure":
                continue
            review = review_evidence(db, project, kind, data["entries"], now)
            if (
                review is None
                or review["scope"] != "project"
                or (phrase is not None and not failure_match(review, phrase))
            ):
                continue
            if redact_sensitive_text(topic) != topic:
                raise ValueError
        except (ValueError, KeyError, TypeError, RecursionError):
            result["warnings"] = ["incomplete_review_search"]
            continue
        item = {"note": path, "topic": topic, "review_id": key, "review_revision": revision}
        if phrase is None:
            item["kind"] = kind
        matches.append(item)
    return {**result, "matches": matches}
