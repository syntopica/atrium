"""Check one hosted memory the server offers, then write and index it here."""

import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from atrium.ingest.record_identity import record_identity
from atrium.ledger.read_record_file import read_record_file
from atrium.remember.index_remembered_record import index_remembered_record
from atrium.review.reviewed_role import reviewed_role
from atrium.store.open_store import open_store
from atrium.sync.sync_report import SyncReport
from atrium.sync.verified_hosted_record import verified_hosted_record
from atrium.synthesize.has_record import has_record
from atrium.synthesize.sync_record_file import sync_record_file
from atrium.synthesize.write_record import write_record


def keep_hosted_record(  # noqa: PLR0913 -- one record, this computer's decisions, the report
    received: Any,
    *,
    registry: Path,
    index: Path,
    forgotten: frozenset[str],
    excluded: frozenset[str],
    reviews: Mapping[str, str],
    report: SyncReport,
) -> None:
    """Keep ``received`` unless it fails the check or the owner of this computer removed it."""
    try:
        record = verified_hosted_record(received)
    except ValueError:
        report.refuse("hosted")
        return
    conversation_id = record["conversation_id"]
    record_id = record_identity(f"synthesis/{conversation_id}", record["episode_id"])
    if record_id in forgotten or conversation_id in excluded:
        return
    new = not has_record(registry, record["job_key"])
    path = write_record(registry, record["job_key"], record)
    sync_record_file(path)
    record = read_record_file(path) or record
    report.received += new
    if reviewed_role(record, reviews) is None:
        return
    try:
        connection = open_store(index)
        try:
            index_remembered_record(connection, record, None, reviews)
        finally:
            connection.close()
    except sqlite3.OperationalError as error:
        # A refresh holds the index; the registry has the record, so the next ingest indexes it.
        if "locked" not in str(error):
            raise
