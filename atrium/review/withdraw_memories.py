"""Record that the owner withdraws hosted memories, and take them off the index."""

import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from atrium.forget.append_ledger import append_ledger
from atrium.review.review_ledger_file import review_ledger_file
from atrium.sql.load_sql import load_sql
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation


def withdraw_memories(index: Path, memories: Mapping[str, dict[str, Any]]) -> bool:
    """Withdraw ``memories`` (record id to record); ``False`` when the index is held.

    The decision is recorded first and stands either way: the next ingest
    drops what a refresh kept this command from dropping.
    """
    append_ledger(
        review_ledger_file(), [{"record_id": key, "event": "withdraw"} for key in memories]
    )
    try:
        connection = open_store(index)
        try:
            with connection:
                for record in memories.values():
                    conversation_id = f"synthesis/{record['conversation_id']}"
                    # The record's vector goes with its row.
                    write_conversation(connection, conversation_id, [])
                    connection.execute(load_sql("store/delete_revision"), (conversation_id,))
        finally:
            connection.close()
    except sqlite3.OperationalError as error:
        if "locked" not in str(error):
            raise
        return False
    return True
