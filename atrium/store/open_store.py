"""Open the index database, creating the schema when absent."""

import sqlite3
from pathlib import Path
from urllib.parse import quote

from atrium.context.ensure_context_indexes import ensure_context_indexes
from atrium.store.enable_wal import enable_wal
from atrium.store.ensure_applied_policy import ensure_applied_policy
from atrium.store.ensure_archive_generation import ensure_archive_generation
from atrium.store.ensure_conversation_revisions import ensure_conversation_revisions
from atrium.store.ensure_dense_generation import ensure_dense_generation
from atrium.store.ensure_note_generation import ensure_note_generation
from atrium.store.ensure_record_hosts import ensure_record_hosts
from atrium.store.ensure_record_total import ensure_record_total
from atrium.store.ensure_supersessions import ensure_supersessions
from atrium.store.schema import SCHEMA
from atrium.store.verify_build_stamp import verify_build_stamp

# Readers must never block behind the writer. This is the one lesson the previous
# system paid for twice: in rollback-journal mode a search waited on every mine
# and took 2m55s at 4% CPU. WAL is safe here because nothing memory-maps this
# database -- the SIGBUS crashes that forced WAL off there came from chromadb
# holding a stale mmap across a checkpoint, and Atrium holds no such handle.
_PRAGMAS = (
    "PRAGMA synchronous = NORMAL",
    "PRAGMA foreign_keys = ON",
)


def open_store(path: Path, *, read_only: bool = False) -> sqlite3.Connection:
    """Return a connection to the index at ``path``.

    A read-only connection never creates the schema: if the index is missing, the
    caller asked to read something that has not been built, and inventing an empty
    database would answer their query with a confident "no results".
    """
    if read_only:
        if not path.exists():
            raise FileNotFoundError(f"no index at {path}; run `atrium ingest` first")
        # The path goes into a URI, so `?` and `#` in a filename would be read
        # as the query and fragment separators and silently open the wrong file.
        uri = f"file:{quote(str(path.resolve()))}?mode=ro"
        connection = sqlite3.connect(uri, uri=True)
        connection.execute("PRAGMA busy_timeout = 30000")
        verify_build_stamp(connection, stamp_if_empty=False)
        return connection

    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    # busy_timeout first: until it is set, this connection has no patience at all.
    connection.execute("PRAGMA busy_timeout = 30000")
    enable_wal(connection)
    for pragma in _PRAGMAS:
        connection.execute(pragma)
    connection.executescript(SCHEMA)
    with connection:
        verify_build_stamp(connection, stamp_if_empty=True)
        ensure_context_indexes(connection)
        ensure_dense_generation(connection)
        ensure_note_generation(connection)
        ensure_record_total(connection)
        ensure_conversation_revisions(connection)
        ensure_supersessions(connection)
        ensure_archive_generation(connection)
        ensure_applied_policy(connection)
        ensure_record_hosts(connection)
    return connection
