"""Index everything that was stored and is not indexed yet."""

import json
import sqlite3
from pathlib import Path

from atrium.ledger.read_record_file import read_record_file
from atrium.server.index_conversation import index_conversation
from atrium.server.index_page import index_page
from atrium.server.note_hosted import note_hosted
from atrium.server.read_unwanted import read_unwanted
from atrium.synthesize.record_path import record_path


def index_pending(data: Path, connection: sqlite3.Connection) -> None:
    """Index what ``unindexed.json`` names, then drop it; call under the index lock."""
    journal = data / "unindexed.json"
    if not journal.exists():
        return
    pending = json.loads(journal.read_bytes())
    conversations: dict[str, set[str]] = {name: set() for name in pending["conversations"]}
    hosted = []
    for job_key in pending["records"]:
        record = read_record_file(record_path(data / "synthesis", job_key))
        if record is not None:
            conversations.setdefault(record["conversation_id"], set()).add(job_key)
            if "writer" in record:
                hosted.append(job_key)
    note_hosted(data, hosted)
    unwanted = read_unwanted(data)
    for conversation_id, job_keys in conversations.items():
        with connection:
            index_conversation(data, connection, conversation_id, job_keys, unwanted)
    for path in pending["pages"]:
        with connection:
            index_page(data, connection, path)
    journal.unlink()
