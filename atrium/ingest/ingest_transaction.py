"""Bind a canonical archive stream to an index transaction of the same generation."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from itertools import chain
from pathlib import Path
from typing import Any

from atrium.ingest.archive_conversations import archive_conversations
from atrium.ingest.policy_sha256 import policy_sha256
from atrium.sql.load_sql import load_sql
from atrium.store.index_generation import index_generation
from atrium.store.open_store import open_store
from atrium.store.read_applied_policy import read_applied_policy
from atrium.store.read_archive_generation import read_archive_generation


@contextmanager
def ingest_transaction(
    index: Path, archive: Path, manifest: dict[str, Any], *, sweep: bool, policy: str
) -> Iterator[tuple[sqlite3.Connection, Iterator[dict[str, Any]]] | None]:
    """Yield None when the pending slice needs a full ingest first.

    A slice needs one when its generation is not the indexed one, or when
    ``policy`` is not what the last full ingest applied: a slice reconciles
    only the conversations it carries, which may be none.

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
            # Shortcuts and the sweep are decided from what is read now, so no
            # other writer may move it. For a slice the read-only check above
            # avoids creating an empty index; this rechecks it under the lock.
            connection.execute(load_sql("store/begin_immediate"))
            # An index that recorded no policy was built under none we know.
            applied = read_applied_policy(connection) or policy_sha256({}, ())
            stale = generation != read_archive_generation(connection) or policy != applied
            if guarded and stale:
                yield None
                return
            yield connection, chain((first,), records) if first is not None else records
