"""Admit an exact reviewed character interval."""

import sqlite3
from typing import Any

from atrium.context.render_hit import render_hit
from atrium.ingest.max_chunk_chars import MAX_CHUNK_CHARS
from atrium.reviewed.pinned_record import pinned_record


def cited_span(
    db: sqlite3.Connection, citation: dict[str, Any], scope: str, kind: str
) -> dict[str, Any]:
    """Restrict project history to the reviewed workspace and redact before slicing."""
    if not isinstance(citation, dict) or set(citation) != {"record_id", "revision", "start", "end"}:
        raise ValueError
    hit, workspace = pinned_record(db, citation["record_id"], citation["revision"])
    roles = {"user", "assistant"} if kind == "procedure" else {"user", "note"}
    if hit.role not in roles or (hit.role != "note" and (scope == "*" or workspace != scope)):
        raise ValueError
    start, end = citation["start"], citation["end"]
    text = render_hit(hit)["text"]
    if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text):
        raise ValueError
    excerpt = text[start:end]
    if len(excerpt) > MAX_CHUNK_CHARS or not excerpt.strip():
        raise ValueError
    return {**citation, "role": hit.role, "text": excerpt, "basis": "redacted_text"}
