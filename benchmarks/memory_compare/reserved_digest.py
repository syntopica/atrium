"""Fingerprint a private project split only after checking its declared boundaries."""

import hashlib
import json

from benchmarks.memory_compare.validate_reservation import validate_reservation


def reserved_digest(rows: list[dict], prior: list[str]) -> str:
    """Bind the question order, source metadata and previous question inventory."""
    validate_reservation(rows, prior)
    payload = json.dumps([rows, prior], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()
