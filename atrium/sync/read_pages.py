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

    The server removes what is not listed, so only a page the index no longer
    has is left out. One that cannot be read now, or changed since its ingest,
    carries the digest it was last listed with, or ``""``: it has no page to send
    and waits for the next ingest. A held back page that was listed before stays
    listed, without a page (one never listed keeps its name here), and so do the
    pages of a provider that ``roots`` no longer maps.
    """
    # shortcut: every page is redacted on every pass; stamp them as records are if it gets slow.
    pages = {f"{p.provider}/{p.path}": p for p in served_pages(connection, roots, held_back)}
    listed = {name: page_digest(page.role, page.text.encode()) for name, page in pages.items()}
    for provider, _role, path, _sha256 in connection.execute(load_sql("sync/served_notes")):
        name = f"{provider}/{path}"
        if provider in roots and (name not in held_back or name in previous):
            listed.setdefault(name, previous.get(name, ""))
    for name, digest in previous.items():
        if name.split("/", 1)[0] not in roots:
            listed.setdefault(name, digest)
    return listed, pages
