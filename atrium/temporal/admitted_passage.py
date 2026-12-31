"""Verify the cited revision before admitting a historical proof."""

import sqlite3
from datetime import datetime

from atrium.reviewed.pinned_record import pinned_record
from atrium.session.redact_sensitive_text import redact_sensitive_text
from atrium.temporal.passage import Passage


def admitted_passage(
    db: sqlite3.Connection, project: str, key: Passage, observed: datetime, *, derived: bool
) -> bool:
    """Treat unavailable or inconsistent evidence as unknown."""
    try:
        hit, workspace = pinned_record(db, key.record_id, key.revision)
        if hit.role != "note" and (
            workspace != project or hit.role not in {"user", "assistant", "episode", "synthesis"}
        ):
            return False
        if hit.role in {"episode", "synthesis"} and not derived:
            return False
        if hit.authored_at is not None:
            authored = datetime.fromisoformat(hit.authored_at)
            if authored.utcoffset() is None or authored > observed:
                return False
        text = redact_sensitive_text(hit.text)
        return key.end <= len(text) and bool(text[key.start : key.end].strip())
    except ValueError:
        return False
