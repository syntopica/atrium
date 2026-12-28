"""Resolve one root lazily so other roots can share the traversal budget."""

import sqlite3
from collections.abc import Iterator

from atrium.context.link_targets import link_targets
from atrium.context.note_path import note_path
from atrium.retrieve.hit import Hit
from atrium.sql.load_sql import load_sql


def root_links(
    connection: sqlite3.Connection, root: Hit, limit: int, seen: set[str], warnings: set[str]
) -> Iterator[tuple[Hit, str]]:
    """Yield each reachable indexed row once across the roots of this request."""
    path = note_path(root.conversation_id)
    if path is None:
        warnings.add("invalid_note_path")
        return
    for candidates in link_targets(root.text, path):
        if not candidates:
            warnings.add("unsafe_link_ignored")
            continue
        rows = []
        for candidate in candidates:
            rows = connection.execute(
                load_sql("context/linked_notes"),
                (root.provider, candidate, limit),
            ).fetchall()
            if rows:
                break
        if not rows:
            warnings.add("unresolved_indexed_link")
        for row in rows:
            if row[0] in seen:
                continue
            seen.add(row[0])
            yield (
                Hit(row[0], row[1], 0.0, "linked", row[2], row[3], row[4], row[5], row[6]),
                root.record_id,
            )
