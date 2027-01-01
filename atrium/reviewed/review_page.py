"""Read one directory page with a guard row on both sides of page boundaries."""

import sqlite3
from collections import Counter
from typing import Any

from atrium.context.note_path import note_path
from atrium.session.redact_sensitive_text import redact_sensitive_text
from atrium.sql.load_sql import load_sql


def review_page(
    db: sqlite3.Connection, directory: str, page: int
) -> tuple[list[tuple[str, str, str, str]], dict[str, Any]]:
    """Never admit a fragment even when its siblings fall on a different page."""
    maximum = 256
    last = 64
    probe = directory + "/review.md"
    if note_path(probe) != probe or type(page) is not int or not 1 <= page <= last:
        raise ValueError
    skip = int(page > 1)
    offset = (page - 1) * maximum - skip
    # In binary order "0" immediately follows "/", excluding sibling directories.
    rows = db.execute(
        load_sql("context/note_directory"),
        (directory + "/", directory + "0", "brain", maximum + skip + 1, offset),
    ).fetchall()
    counts = Counter(row[2] for row in rows)
    more = len(rows) > maximum + skip
    result: dict[str, Any] = {"warnings": []}
    if more and page < last:
        result["next_page"] = page + 1
    selected = []
    for row in rows[skip : skip + maximum]:
        path = row[2]
        if counts[path] == 1 and note_path(path) == path and redact_sensitive_text(path) == path:
            selected.append(row)
    if more or len(selected) != len(rows[skip : skip + maximum]):
        result["warnings"].append("incomplete_review_search")
    return selected, result
