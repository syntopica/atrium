"""Local review integration fixture."""

import hashlib

from atrium.ingest.to_note_records import to_note_records
from atrium.store.write_conversation import write_conversation


def write_local_note(db, path, text, role="note"):
    rows = list(
        to_note_records(
            {"path": path, "text": text, "sha256": hashlib.sha256(text.encode()).hexdigest()},
            role=role,
        )
    )
    with db:
        write_conversation(db, path, rows)
    return rows[0]
