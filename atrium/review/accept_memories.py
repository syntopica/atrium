"""Record that the owner accepts hosted memories, and index them as accepted."""

import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from atrium.forget.append_ledger import append_ledger
from atrium.remember.index_remembered_record import index_remembered_record
from atrium.review.review_ledger_file import review_ledger_file
from atrium.review.review_states import review_states
from atrium.store.open_store import open_store


def accept_memories(index: Path, memories: Mapping[str, dict[str, Any]]) -> bool:
    """Accept ``memories`` (record id to record); ``False`` when the index is held.

    The decision is recorded first and stands either way: the next ingest
    indexes what a refresh kept this command from indexing.
    """
    from atrium.embed.embedder import Embedder

    ledger = review_ledger_file()
    append_ledger(ledger, [{"record_id": key, "event": "accept"} for key in memories])
    reviews = review_states(ledger)
    try:
        connection = open_store(index)
        try:
            embedder = Embedder()
            for record in memories.values():
                index_remembered_record(connection, record, embedder, reviews)
        finally:
            connection.close()
    except sqlite3.OperationalError as error:
        if "locked" not in str(error):
            raise
        return False
    return True
