"""Recognize one incoming link even if a chunk cites a note repeatedly."""

import sqlite3

from atrium.retrieve.hit import Hit
from atrium.reviewed.incoming_spans import incoming_spans


def links_to_note(
    db: sqlite3.Connection, destination: Hit, origin: str, text: str, warnings: set[str]
) -> bool:
    """Avoid lookups for unrelated paths and reject shadowed candidates."""
    return next(incoming_spans(db, destination, origin, text, warnings), None) is not None
