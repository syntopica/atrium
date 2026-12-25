"""The registry records behind the episodes the local index serves."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

from atrium.ledger.read_record_file import read_record_file
from atrium.sync.exported_record import ExportedRecord
from atrium.sync.redact_output import redact_output
from atrium.sync.served_rows import served_rows
from atrium.synthesize.record_path import record_path


def served_records(
    connection: sqlite3.Connection, registry: Path, held_back: frozenset[str]
) -> Iterator[ExportedRecord]:
    """Yield one redacted record per served episode, one at a time.

    ``served_rows`` chooses them. A record file that is missing or damaged is
    passed over, and so is one whose output cannot be redacted safely
    (``redact_output``).
    """
    for job_key, project in served_rows(connection, held_back):
        record = read_record_file(record_path(registry, job_key))
        if record is None or not isinstance(record.get("output"), dict):
            continue
        output = redact_output(record["output"])
        if output is None:
            continue
        record["output"] = output
        yield ExportedRecord(job_key, record, project)
