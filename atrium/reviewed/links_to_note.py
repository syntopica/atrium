"""Recognize one incoming link even if a chunk cites a note repeatedly."""

import sqlite3

from atrium.context.link_targets import link_targets
from atrium.context.resolve_note_link import resolve_note_link
from atrium.retrieve.hit import Hit


def links_to_note(
    db: sqlite3.Connection, destination: Hit, origin: str, text: str, warnings: set[str]
) -> bool:
    """Avoid lookups for unrelated paths and reject shadowed candidates."""
    for candidates in link_targets(text, origin, warnings=warnings):
        if destination.conversation_id not in candidates:
            continue
        rows = resolve_note_link(db, destination.provider, candidates, 1)
        if rows and rows[0][2] == destination.conversation_id:
            return True
    return False
