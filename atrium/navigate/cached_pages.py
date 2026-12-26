"""Build the navigation tree from trusted indexed note chunks only."""

from contextlib import closing
from functools import lru_cache
from itertools import groupby
from operator import itemgetter
from pathlib import Path
from typing import Any

from atrium.context.note_path import note_path
from atrium.navigate.navigation_page import navigation_page
from atrium.session.redact_sensitive_text import redact_sensitive_text
from atrium.sql.load_sql import load_sql
from atrium.store.open_store import open_store


@lru_cache(maxsize=1)
def cached_pages(
    index: Path, _generation: tuple[tuple[int, ...], ...]
) -> dict[str, dict[str, Any]]:
    """Keep only one index generation, never a copy in the wiki or a cache file."""
    pages = {}
    with closing(open_store(index, read_only=True)) as connection:
        chunks = connection.execute(load_sql("navigate/note_chunks"))
        for path, group in groupby(chunks, key=itemgetter(0)):
            if not note_path(path) or not path.isprintable() or redact_sensitive_text(path) != path:
                continue
            rows = list(group)
            title, digest = rows[0][1] or path, rows[0][3]
            body = "\n\n".join(row[2] for row in rows)
            pages[path] = navigation_page(title, body, digest)
    return pages
