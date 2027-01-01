"""Find review candidates only inside already admitted backlink results."""

import sqlite3
from typing import Any

from atrium.reviewed.dependency_span import dependency_span
from atrium.reviewed.incoming_spans import incoming_spans
from atrium.reviewed.pinned_record import pinned_record
from atrium.session.redact_sensitive_text import redact_sensitive_text


def dependency_suggestions(
    db: sqlite3.Connection, destination: tuple[str, str], result: dict[str, Any]
) -> list[dict[str, Any]]:
    """Use the same snapshot and redacted coordinates as an explicit source read."""
    note, _ = pinned_record(db, *destination)
    suggestions = []
    for item in result.get("backlinks", result.get("evidence", [])):
        key = item["record_id"]
        revision = item.get("revision") or item["source_sha256"]
        source, _ = pinned_record(db, key, revision)
        text = redact_sensitive_text(source.text)
        spans = [
            span
            for start, end in incoming_spans(db, note, source.conversation_id, text, set())
            if (span := dependency_span(text, start, end)) is not None
        ]
        if spans:
            suggestions.append(
                {
                    "record_id": key,
                    "revision": revision,
                    "destination": {"record_id": note.record_id, "revision": note.source_sha256},
                    "reviewed": False,
                    "spans": spans,
                }
            )
    return suggestions
