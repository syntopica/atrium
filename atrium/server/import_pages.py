"""Store the pages the source sent, then index them."""

import sqlite3
from pathlib import Path

from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.index_pending import index_pending
from atrium.server.inside_folder import inside_folder
from atrium.server.mark_pending import mark_pending
from atrium.server.publish_bytes_atomically import publish_bytes_atomically
from atrium.server.valid_page import valid_page
from atrium.sync.exported_page import ExportedPage


def import_pages(data: Path, connection: sqlite3.Connection, pages: list[ExportedPage]) -> None:
    """Keep each valid page as ``pages/<provider>/<role>/<path>``; skip the others."""
    pages = [page for page in pages if valid_page(page)]
    with hold_data_lock(data):
        mark_pending(data, pages=[page.path for page in pages])
        for page in pages:
            provider = data / "pages" / page.provider
            publish_bytes_atomically(data, provider / page.role / page.path, page.text.encode())
            other = provider / ("source" if page.role == "note" else "note") / page.path
            inside_folder(data, other).unlink(missing_ok=True)
        index_pending(data, connection)
