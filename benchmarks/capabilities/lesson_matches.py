"""Recheck each backlink selection against the exact redacted source passage."""

import sqlite3

from atrium.reviewed.backlinks import backlinks
from atrium.reviewed.dependency_suggestions import dependency_suggestions
from atrium.reviewed.incoming_spans import incoming_spans
from atrium.reviewed.pinned_record import pinned_record


def lesson_matches(
    db: sqlite3.Connection, pin: tuple[str, str]
) -> dict[tuple[str, int, int], bool]:
    """Map resolved occurrences to setup hints across every page."""
    destination, _ = pinned_record(db, *pin)
    matches = {}
    page = 1
    while True:
        menu = backlinks(db, pin, "course", page)
        if menu["warnings"]:
            raise ValueError(menu["warnings"])
        for entry in menu["backlinks"]:
            key = entry["record_id"]
            selection = backlinks(db, pin, "course", page, [key, entry["revision"]])
            evidence = selection["evidence"][0]
            if evidence["truncated"]:
                raise ValueError("Incomplete selected source")
            hints = dependency_suggestions(db, pin, selection)
            for start, end in incoming_spans(
                db, destination, entry["path"], evidence["text"], set()
            ):
                matches[key, start, end] = any(
                    span["reason"] == "setup_instruction"
                    and span["start"] <= start
                    and end <= span["end"]
                    for hint in hints
                    for span in hint["spans"]
                )
        if "next_page" not in menu:
            return matches
        page = menu["next_page"]
