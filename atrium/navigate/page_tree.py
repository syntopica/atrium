"""Invalidate the in-memory tree when the database or its WAL changes."""

from pathlib import Path
from typing import Any

from atrium.navigate.cached_pages import cached_pages


def page_tree(index: Path) -> dict[str, dict[str, Any]]:
    """Include note-only edits, which need not change the vector or archive generations."""
    index = index.resolve()
    generation = []
    for path in (index, index.with_name(index.name + "-wal")):
        try:
            stamp = path.stat()
        except FileNotFoundError:
            continue
        # Opening a read-only WAL database can create an empty sidecar.
        if path != index and not stamp.st_size:
            continue
        generation.append((stamp.st_ino, stamp.st_size, stamp.st_mtime_ns, stamp.st_ctime_ns))
    return cached_pages(index, tuple(generation))
