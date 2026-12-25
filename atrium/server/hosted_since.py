"""The hosted memories noted after one position."""

import json
from pathlib import Path
from typing import Any

from atrium.forget.ledger_events import ledger_events
from atrium.ingest.record_identity import record_identity
from atrium.ledger.read_record_file import read_record_file
from atrium.server.hosted_order_file import hosted_order_file
from atrium.server.read_unwanted import read_unwanted
from atrium.synthesize.record_path import record_path

# A computer reads an answer of 16 MiB at most, and one record can be 4 MiB.
_ANSWER_BYTES = 8 * 1024 * 1024
_ANSWER_RECORDS = 200


def hosted_since(data: Path, after: int) -> tuple[int, list[dict[str, Any]]]:
    """Return the last position read and the ``sequence`` and ``record`` of each memory.

    A position past the end, as after a server restored from an older copy,
    answers the end and no record. A removed record is passed over, and so is one
    the owner had forgotten or excluded but whose file is not removed yet.
    """
    lines = ledger_events(hosted_order_file(data))
    if after > len(lines):
        return len(lines), []
    forgotten, excluded, _ = read_unwanted(data)
    records: list[dict[str, Any]] = []
    last, size = after, 0
    for sequence, line in enumerate(lines[after:], after + 1):
        record = read_record_file(record_path(data / "synthesis", line["job_key"]))
        if record is not None and not (
            record["conversation_id"] in excluded
            or record_identity(f"synthesis/{record['conversation_id']}", record["episode_id"])
            in forgotten
        ):
            size += len(json.dumps(record))
            if records and size > _ANSWER_BYTES:
                break
            records.append({"sequence": sequence, "record": record})
        last = sequence
        if len(records) == _ANSWER_RECORDS:
            break
    return last, records
