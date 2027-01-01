"""Identify the exact links that resolved to one destination note."""

import sqlite3
from collections.abc import Iterator

from atrium.context.link_occurrences import link_occurrences
from atrium.context.resolve_note_link import resolve_note_link
from atrium.retrieve.hit import Hit


def incoming_spans(
    db: sqlite3.Connection, destination: Hit, origin: str, text: str, warnings: set[str]
) -> Iterator[tuple[int, int]]:
    """Apply relative-path precedence separately for each link."""
    for start, end, candidates in link_occurrences(text, origin, warnings=warnings):
        if destination.conversation_id not in candidates:
            continue
        rows = resolve_note_link(db, destination.provider, candidates, 1)
        if rows and rows[0][2] == destination.conversation_id:
            yield start, end
