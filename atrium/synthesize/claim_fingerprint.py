"""What a record claims, apart from the bookkeeping of the run that wrote it."""

import json

_CLAIMED = (
    "conversation_id",
    "episode_id",
    "event_ids",
    "revision_sha256",
    "supersedes",
    "output",
)


def claim_fingerprint(record: object) -> str:
    """Return a canonical text of the durable fields, or of a value that is no record."""
    claimed = [record.get(name) for name in _CLAIMED] if isinstance(record, dict) else record
    return json.dumps(claimed, sort_keys=True)
