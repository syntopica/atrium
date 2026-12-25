"""The registry records behind the episodes the local index serves."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forgotten_ids import forgotten_ids
from atrium.ledger.read_record_file import read_record_file
from atrium.sql.load_sql import load_sql
from atrium.sync.exported_record import ExportedRecord
from atrium.sync.redact_strings import redact_strings
from atrium.synthesize.record_path import record_path


def served_records(
    connection: sqlite3.Connection, registry: Path, held_back: frozenset[str]
) -> Iterator[ExportedRecord]:
    """Yield one redacted record per served episode, one at a time.

    The index decides: which recipe of an episode, and which project. The forget
    ledger is read again because a record forgotten since the last ingest is
    still indexed. A record file that is missing or damaged is passed over, and
    so is every job key in ``held_back``.
    """
    forgotten = forgotten_ids(forget_ledger_file())
    for record_id, job_key, project in connection.execute(load_sql("sync/served_synthesis")):
        if record_id in forgotten or job_key in held_back:
            continue
        record = read_record_file(record_path(registry, job_key))
        if record is None or not isinstance(record.get("output"), dict):
            continue
        record["output"] = redact_strings(record["output"])
        yield ExportedRecord(job_key, record, project)
