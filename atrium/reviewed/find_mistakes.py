"""Find procedure selectors in a bounded directory of curated reviews."""

import sqlite3
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from atrium.context.note_path import note_path
from atrium.reviewed.failure_match import failure_match
from atrium.session.redact_sensitive_text import redact_sensitive_text
from atrium.sql.load_sql import load_sql


def find_mistakes(
    db: sqlite3.Connection, project: str, directory: str, phrase: str
) -> dict[str, Any]:
    """Report partial coverage explicitly and never elect a winner by frequency."""
    maximum = 256
    phrase_limit = 500
    probe = directory + "/review.md"
    if (
        not project
        or project == "*"
        or note_path(probe) != probe
        or len(phrase.rstrip("\n")) > phrase_limit
    ):
        raise ValueError
    phrase = " ".join(phrase.casefold().split())
    if not phrase:
        raise ValueError
    # In binary order "0" immediately follows "/", so the range excludes sibling directories.
    rows = db.execute(
        load_sql("context/review_directory"), (directory + "/", directory + "0", maximum + 1)
    ).fetchall()
    counts = Counter(row[2] for row in rows)
    matches = []
    incomplete = len(rows) > maximum
    now = datetime.now(UTC)
    for key, text, path, revision in rows[:maximum]:
        if counts[path] != 1 or note_path(path) != path or redact_sensitive_text(path) != path:
            incomplete = True
            continue
        try:
            topic = failure_match(db, project, text, phrase, now)
        except (ValueError, KeyError, TypeError, RecursionError):
            incomplete = True
            continue
        if topic is not None:
            matches.append(
                {"note": path, "topic": topic, "review_id": key, "review_revision": revision}
            )
    return {"matches": matches, "warnings": ["incomplete_review_search"] if incomplete else []}
