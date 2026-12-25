"""The note pages the local index serves, read back from their folders."""

import hashlib
import sqlite3
from collections.abc import Iterator, Mapping
from pathlib import Path

from atrium.session.redact_sensitive_text import redact_sensitive_text
from atrium.sql.load_sql import load_sql
from atrium.sync.exported_page import ExportedPage


def served_pages(
    connection: sqlite3.Connection, roots: Mapping[str, Path], held_back: frozenset[str]
) -> Iterator[ExportedPage]:
    """Yield one redacted page per indexed note of the providers in ``roots``.

    A page is passed over when it is held back (as ``provider/path``), cannot be
    read, resolves outside its folder, or no longer has the indexed hash: a
    changed page waits for the next ingest.
    """
    notes = connection.execute(load_sql("sync/served_notes")).fetchall()
    for provider, role, path, sha256 in notes:
        if provider not in roots or f"{provider}/{path}" in held_back:
            continue
        try:
            file = (roots[provider] / path).resolve()
            if not file.is_relative_to(roots[provider].resolve()) or not file.is_file():
                continue
            raw = file.read_bytes()
        except (OSError, RuntimeError):  # RuntimeError: a symlink loop before 3.13
            continue
        if hashlib.sha256(raw).hexdigest() != sha256:
            continue
        text = redact_sensitive_text(raw.decode("utf-8", errors="replace"))
        yield ExportedPage(provider, role, path, hashlib.sha256(text.encode()).hexdigest(), text)
