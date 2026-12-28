"""Check the read snapshot before using the retrieval indexes."""

import sqlite3
from typing import Any

from atrium.context.context_indexes_ready import context_indexes_ready
from atrium.sql.load_sql import load_sql
from atrium.store.verify_build_stamp import verify_build_stamp


def ready_for_context(connection: sqlite3.Connection, response: dict[str, Any]) -> bool:
    """Distinguish a missing index from a valid, empty one."""
    verify_build_stamp(connection, stamp_if_empty=False)
    if not context_indexes_ready(connection):
        response["warnings"].append("context_indexes_missing_run_prepare_context")
        response["index_status"] = "unavailable"
        return False
    response["index_status"] = (
        "ready" if connection.execute(load_sql("store/any_record")).fetchone() else "empty"
    )
    return True
