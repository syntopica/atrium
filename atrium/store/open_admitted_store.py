"""Open the index for a reader that serves its text."""

import json
import sqlite3
from pathlib import Path

from atrium.erase.read_erased import read_erased
from atrium.sql.load_sql import load_sql
from atrium.state.state_directory import state_directory
from atrium.store.erasure_unfinished_error import ErasureUnfinishedError
from atrium.store.open_store import open_store


def open_admitted_store(index: Path) -> sqlite3.Connection:
    """Return a read-only connection, unless the index holds an erased conversation.

    The permanent list of erasures is written before anything is removed, so an
    erasure that died halfway and an older index put back from a backup both
    stay closed until their rows are gone. Writers and diagnostics keep using
    ``open_store``: they are what removes and reports those rows.

    Raises:
        ErasureUnfinishedError: rows of an erased conversation are still there.
    """
    connection = open_store(index, read_only=True)
    try:
        erased = read_erased(state_directory())
        indexed = [name for one in erased for name in (one, f"synthesis/{one}")]
        if (
            indexed
            and connection.execute(
                load_sql("store/any_erased_record"), (json.dumps(indexed),)
            ).fetchone()
        ):
            raise ErasureUnfinishedError(
                "the index still holds an erased conversation: run `atrium erase --apply`, or "
                "`atrium ingest` and `atrium ingest-synthesis` after restoring an older index"
            )
    except BaseException:
        connection.close()
        raise
    return connection
