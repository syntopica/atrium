"""The fingerprint by which both sides know a record needs no resending."""

import hashlib
import json

from atrium.sync.exported_record import ExportedRecord


def record_digest(exported: ExportedRecord) -> str:
    """Return the SHA-256 of the canonical JSON of the record and its project.

    The server adds ``received_from`` and ``workspace`` to the record it stores,
    so neither counts: the project is hashed once, as ``project``. The JSON stays
    ASCII, so a lone surrogate in a record cannot fail the encoding.
    """
    record = {
        key: value
        for key, value in exported.record.items()
        if key not in ("received_from", "workspace")
    }
    canonical = json.dumps(
        {"record": record, "project": exported.project}, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()
