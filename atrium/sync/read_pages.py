"""The complete page list of the source, and the pages themselves."""

import hashlib
import sqlite3
from collections.abc import Mapping
from pathlib import Path

from atrium.sql.load_sql import load_sql
from atrium.sync.exported_page import ExportedPage
from atrium.sync.served_pages import served_pages


def read_pages(
    connection: sqlite3.Connection,
    roots: Mapping[str, Path],
    held_back: frozenset[str],
    previous: Mapping[str, str],
) -> tuple[dict[str, str], dict[str, ExportedPage]]:
    """Return digest and page by ``provider/path``.

    An indexed page that cannot be read now, or changed since its ingest, is
    listed with the digest it was last listed with: absent would delete it on
    the server, while it only waits for the next ingest.
    """
    # shortcut: every page is redacted on every pass; stamp them as records are if it gets slow.
    pages = {f"{p.provider}/{p.path}": p for p in served_pages(connection, roots, held_back)}
    listed = {name: hashlib.sha256(p.text.encode()).hexdigest() for name, p in pages.items()}
    for provider, _role, path, _sha256 in connection.execute(load_sql("sync/served_notes")):
        name = f"{provider}/{path}"
        if provider in roots and name not in held_back and name in previous:
            listed.setdefault(name, previous[name])
    return listed, pages
