"""One pass: server state, source files, pages, records."""

import sqlite3
import time
from pathlib import Path

from atrium.store.open_store import open_store
from atrium.sync.compare_records import compare_records
from atrium.sync.exported_page import ExportedPage
from atrium.sync.pending_records import pending_records
from atrium.sync.read_connection import read_connection
from atrium.sync.read_held_back import read_held_back
from atrium.sync.read_pages import read_pages
from atrium.sync.read_server_state import read_server_state
from atrium.sync.redaction_fingerprint import redaction_fingerprint
from atrium.sync.send_pages import send_pages
from atrium.sync.send_records import send_records
from atrium.sync.send_source_files import send_source_files
from atrium.sync.served_rows import served_rows
from atrium.sync.source_files import source_files
from atrium.sync.sync_error import SyncError
from atrium.sync.sync_report import SyncReport
from atrium.sync.sync_state import SyncState


def run_sync_pass(
    state: Path,
    index: Path,
    *,
    confirm_removal: bool = False,
    full: bool = False,
    limit: int | None = None,
) -> SyncReport:
    """Send what the server lacks of what ``index`` serves.

    Raises:
        SyncError: the pass stopped; what was acknowledged stays recorded.
    """
    connection = read_connection(state)
    server_id, source = read_server_state(connection)
    memory = SyncState.load(state / "sync" / "state.json")
    held_back = read_held_back(state)
    files: dict[str, bytes] = {}
    listed: dict[str, str] = {}
    pages: dict[str, ExportedPage] = {}
    try:
        store = open_store(index, read_only=True)
    except (OSError, sqlite3.Error):
        raise SyncError("no readable index: run `atrium ingest` first") from None
    # Everything is read here: no transaction stays open while the server is waited for.
    try:
        rows = served_rows(store, held_back)
        if source:
            files = source_files(store, state)
            listed, pages = read_pages(store, connection.pages, held_back, memory.pages)
    finally:
        store.close()
    report = SyncReport()
    served = {job_key for job_key, _ in rows}
    memory.records = {key: entry for key, entry in memory.records.items() if key in served}
    try:
        if source:
            send_source_files(connection, files, report)
            send_pages(connection, listed, pages, report, confirm_removal=confirm_removal)
            memory.pages = listed
        # A day-old comparison also repairs what the state wrongly holds as sent.
        if full or server_id != memory.server_id or abs(time.time() - memory.compared_at) > 86400:  # noqa: PLR2004
            compare_records(connection, memory)
            memory.server_id, memory.compared_at = server_id, time.time()
        pending = pending_records(
            rows,
            state / "synthesis",
            memory,
            redaction_fingerprint(),
            source=source,
            full=full,
            limit=limit,
        )
        send_records(connection, pending, memory, report)
    finally:
        report.held_back = sum(entry[1] == "" for entry in memory.records.values())
        memory.save()
    return report
