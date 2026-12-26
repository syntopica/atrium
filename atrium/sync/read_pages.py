"""The complete page list of the source, and the pages themselves."""

import sqlite3
from collections.abc import Mapping
from pathlib import Path

from atrium.sql.load_sql import load_sql
from atrium.sync.exported_page import ExportedPage
from atrium.sync.page_digest import page_digest
from atrium.sync.served_pages import served_pages


def read_pages(
    connection: sqlite3.Connection,
    roots: Mapping[str, Path],
    held_back: frozenset[str],
    previous: Mapping[str, str],
) -> tuple[dict[str, str], dict[str, ExportedPage]]:
    """Return digest and page by ``provider/path``.

    Every indexed page of a folder in ``roots`` that is not held back is listed,
    because the server removes what is not. One that cannot be read now, or
    changed since its ingest, carries the digest it was last listed with, or
    ``""``: it has no page to send and waits for the next ingest.
    """
    # shortcut: every page is redacted on every pass; stamp them as records are if it gets slow.
    pages = {f"{p.provider}/{p.path}": p for p in served_pages(connection, roots, held_back)}
    listed = {name: page_digest(page.role, page.text.encode()) for name, page in pages.items()}
    for provider, _role, path, _sha256 in connection.execute(load_sql("sync/served_notes")):
        name = f"{provider}/{path}"
        if provider in roots and name not in held_back:
            listed.setdefault(name, previous.get(name, ""))
    return listed, pages
