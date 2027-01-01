"""Find procedure selectors in a bounded directory of curated reviews."""

import sqlite3
from typing import Any

from atrium.reviewed.review_matches import review_matches


def find_mistakes(
    db: sqlite3.Connection, project: str, directory: str, phrase: str, page: int = 1
) -> dict[str, Any]:
    """Reject empty and oversized failure phrases before opening the directory."""
    phrase_limit = 500
    if len(phrase.rstrip("\n")) > phrase_limit or not phrase.strip():
        raise ValueError
    return review_matches(db, project, directory, page, " ".join(phrase.casefold().split()))
