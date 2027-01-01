"""Find procedure selectors in a bounded directory of curated reviews."""

import sqlite3
from typing import Any

from atrium.reviewed.review_matches import review_matches


def find_mistakes(
    db: sqlite3.Connection, project: str, directory: str, phrase: str, page: int = 1
) -> dict[str, Any]:
    """Reject empty and oversized failure phrases before opening the directory."""
    phrase_limit = 500
    query = phrase.removesuffix("\n")
    phrases = tuple(" ".join(line.casefold().split()) for line in query.split("\n"))
    if len(query) > phrase_limit or not all(phrases):
        raise ValueError
    return review_matches(db, project, directory, page, phrases)
