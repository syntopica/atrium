"""Discover incoming links without exposing source text until selected."""

import sqlite3
from typing import Any

from atrium.context.note_path import note_path
from atrium.context.render_evidence import render_evidence
from atrium.reviewed.links_to_note import links_to_note
from atrium.reviewed.pinned_record import pinned_record
from atrium.session.redact_sensitive_text import redact_sensitive_text
from atrium.sql.load_sql import load_sql


def backlinks(
    db: sqlite3.Connection,
    destination: tuple[str, str],
    directory: str,
    page: int,
    source: list[str] | None = None,
) -> dict[str, Any]:
    """Validate both ends of a selected edge inside the caller's read snapshot."""
    note, _ = pinned_record(db, *destination)
    probe = directory + "/note.md"
    maximum, last = 256, 64
    if (
        note.role != "note"
        or note_path(note.conversation_id) != note.conversation_id
        or note_path(probe) != probe
        or type(page) is not int
        or not 1 <= page <= last
    ):
        raise ValueError
    rows = db.execute(
        load_sql("context/note_directory"),
        (directory + "/", directory + "0", note.provider, maximum + 1, (page - 1) * maximum),
    ).fetchall()
    menu = []
    warnings = set()
    for key, text, path, revision in rows[:maximum]:
        if path == note.conversation_id:
            continue
        if note_path(path) != path or redact_sensitive_text(path) != path:
            warnings.add("incomplete_backlink_search")
            continue
        if source is not None and source != [key, revision]:
            continue
        if not links_to_note(db, note, path, text, warnings):
            continue
        if source is not None:
            hit, _ = pinned_record(db, key, revision)
            return {"evidence": [render_evidence(hit, "", 2000, "backlink", note.record_id)]}
        menu.append({"record_id": key, "revision": revision, "path": path})
    if source is not None:
        raise ValueError
    result: dict[str, Any] = {"backlinks": menu}
    if len(rows) > maximum:
        if page < last:
            result["next_page"] = page + 1
        else:
            warnings.add("incomplete_backlink_search")
    return {**result, "warnings": sorted(warnings)}
