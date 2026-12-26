"""Write a complete note stream in the caller's transaction."""

import sqlite3
from collections.abc import Iterable

from atrium.ingest.to_note_records import to_note_records
from atrium.store.delete_absent_conversations import delete_absent_conversations
from atrium.store.write_conversation import UNCHANGED, write_conversation


def ingest_note_stream(
    connection: sqlite3.Connection,
    provider: str,
    notes: Iterable[dict[str, str]],
    *,
    role: str = "note",
    sweep: bool = True,
) -> tuple[int, int, int, int]:
    """Return file, written record, unchanged note and deleted record counts."""
    total = unchanged = 0
    seen: set[str] = set()
    for note in notes:
        written = write_conversation(
            connection, note["path"], to_note_records(note, provider, role)
        )
        unchanged += written == UNCHANGED
        total += max(written, 0)
        seen.add(note["path"])
    removed = delete_absent_conversations(connection, provider, seen) if sweep else 0
    return len(seen), total, unchanged, removed
