"""Follow one hop of safe curated links using only the selected index."""

import sqlite3

from atrium.context.root_links import root_links
from atrium.retrieve.hit import Hit


def linked_hits(
    connection: sqlite3.Connection, roots: list[Hit], limit: int, *, diverse: bool = False
) -> tuple[list[tuple[Hit, str]], list[str]]:
    """Follow direct roots only; cycles never enqueue another expansion."""
    found: list[tuple[Hit, str]] = []
    warnings: set[str] = set()
    seen = {hit.record_id for hit in roots}
    streams = [root_links(connection, root, limit, seen, warnings) for root in roots]
    while streams:
        active = []
        for stream in streams:
            for item in stream:
                found.append(item)
                if len(found) >= limit:
                    return found, sorted(warnings)
                if diverse:
                    active.append(stream)
                    break
        streams = active
    return found, sorted(warnings)
