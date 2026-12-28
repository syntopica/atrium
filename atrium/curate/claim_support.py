"""Locate a literal claim within its episode, without returning any transcript text."""

import json
import sqlite3
from typing import Any

from atrium.ingest.record_identity import record_identity
from atrium.sql.load_sql import load_sql


def claim_support(index: sqlite3.Connection, record: dict[str, Any], fact: str) -> dict[str, Any]:
    """Report zero-based character offsets in the indexed message at the cited revision."""
    revision = record.get("revision_sha256")
    events = record.get("event_ids")
    if not revision or not isinstance(events, list) or not events:
        return {"support": "synthesis_only"}
    conversation = record["conversation_id"]
    keys = [record_identity(conversation, e) for e in events if isinstance(e, str) and e]
    rows = index.execute(
        load_sql("curate/claim_source"), (fact, json.dumps(keys), conversation)
    ).fetchall()
    if not rows:
        return {"support": "source_missing"}
    if any(sha != revision for _, sha, _ in rows):
        return {"support": "revision_changed"}
    for rid, _, start in rows:
        if start >= 0:
            return {"support": "verbatim", "record_id": rid, "span": [start, start + len(fact)]}
    return {"support": "not_verbatim"}
