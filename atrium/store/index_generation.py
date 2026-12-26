"""Read the index generation without creating any state."""

from contextlib import closing
from pathlib import Path

from atrium.store.open_store import open_store
from atrium.store.read_archive_generation import read_archive_generation


def index_generation(index: Path) -> str | None:
    """An absent index, like a legacy index, requires a full ingest."""
    if not index.is_file() or index.stat().st_size == 0:
        return None
    with closing(open_store(index, read_only=True)) as reader:
        return read_archive_generation(reader)
