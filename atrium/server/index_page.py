"""Index one page path from what the server folder holds."""

import hashlib
import sqlite3
from pathlib import Path

from atrium.ingest.to_note_records import to_note_records
from atrium.store.write_conversation import write_conversation


def index_page(data: Path, connection: sqlite3.Connection, path: str) -> None:
    """Write the rows of ``path``, or remove them when no provider holds it; the caller commits.

    The index names a page by its path alone, so of two providers with one path
    only one is served, as in a local index.
    """
    rows = []
    for provider in sorted((data / "pages").glob("*")):
        for role in ("note", "source"):
            file = provider / role / path
            if file.is_file():
                content = file.read_bytes()
                note = {
                    "path": path,
                    "text": content.decode("utf-8"),
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
                rows = list(to_note_records(note, provider.name, role))
    write_conversation(connection, path, rows)
