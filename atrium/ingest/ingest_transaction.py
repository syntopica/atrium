"""Bind a canonical archive stream to an index transaction of the same generation."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from itertools import chain
from pathlib import Path
from typing import Any

from atrium.ingest.archive_conversations import archive_conversations
from atrium.sql.load_sql import load_sql
from atrium.store.index_generation import index_generation
from atrium.store.open_store import open_store
from atrium.store.read_archive_generation import read_archive_generation


@contextmanager
def ingest_transaction(
    index: Path, archive: Path, manifest: dict[str, Any], *, sweep: bool
) -> Iterator[tuple[sqlite3.Connection, Iterator[dict[str, Any]]] | None]:
    """Yield None when the pending slice needs a full ingest first.

    Scribe replaces exports by rename. Keep the same stream open to consume
    the manifest and the rest, including slices that have no conversations.
    """
    with archive.open(encoding="utf-8") as handle:
        records = archive_conversations(handle, archive, manifest)
        first = next(records, None)
        guarded = not sweep and "generationId" in manifest
        generation = manifest.get("generationId")
        if guarded and (not generation or generation != index_generation(index)):
            yield None
            return
        with closing(open_store(index)) as connection, connection:
            if guarded:
                # The read-only check avoids creating an empty index. Recheck
                # with the writer reserved in case another ingest finished.
                connection.execute(load_sql("store/begin_immediate"))
                if generation != read_archive_generation(connection):
                    yield None
                    return
            yield connection, chain((first,), records) if first is not None else records
