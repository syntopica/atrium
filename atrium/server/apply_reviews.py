"""Apply the decisions that changed since the last time, without a rebuild."""

import json
from pathlib import Path

from atrium.ingest.record_identity import record_identity
from atrium.ledger.read_record_file import read_record_file
from atrium.review.review_ledger_file import review_ledger_file
from atrium.review.review_states import review_states
from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.index_pending import index_pending
from atrium.server.mark_pending import mark_pending
from atrium.server.publish_bytes_atomically import publish_bytes_atomically
from atrium.store.open_store import open_store


def apply_reviews(data: Path) -> None:
    """Index again each conversation holding a record whose decision changed.

    The job keys come from the registry, because a withdrawn record left the
    index and nothing there leads back to it. The journal names them before
    the index changes, so a start after a crash finishes the work.
    """
    with hold_data_lock(data):
        states = review_states(review_ledger_file({"ATRIUM_STATE": str(data)}))
        saved = data / "reviewed.json"
        applied = json.loads(saved.read_bytes()) if saved.exists() else {}
        changed = {record_id for record_id, _ in states.items() ^ applied.items()}
        if changed:
            job_keys: dict[str, set[str]] = {}
            affected: set[str] = set()
            for path in (data / "synthesis" / "records").glob("*.json"):
                record = read_record_file(path)
                if record is None:
                    continue
                conversation_id = record["conversation_id"]
                job_keys.setdefault(conversation_id, set()).add(path.stem)
                index_id = f"synthesis/{conversation_id}"
                if record_identity(index_id, record["episode_id"]) in changed:
                    affected.add(conversation_id)
            mark_pending(data, records=[key for name in affected for key in job_keys[name]])
            connection = open_store(data / "index.sqlite3")
            try:
                index_pending(data, connection)
            finally:
                connection.close()
        publish_bytes_atomically(data, saved, json.dumps(states).encode())
