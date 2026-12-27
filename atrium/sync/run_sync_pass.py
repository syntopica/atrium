"""One pass: server state, hosted memories, source files, pages, records."""

import time
from pathlib import Path

from atrium.sync.compare_records import compare_records
from atrium.sync.exported_page import ExportedPage
from atrium.sync.lacking_records import lacking_records
from atrium.sync.open_served_index import open_served_index
from atrium.sync.pending_records import pending_records
from atrium.sync.read_connection import read_connection
from atrium.sync.read_held_back import read_held_back
from atrium.sync.read_pages import read_pages
from atrium.sync.read_server_state import read_server_state
from atrium.sync.receive_hosted import receive_hosted
from atrium.sync.redaction_fingerprint import redaction_fingerprint
from atrium.sync.send_pages import send_pages
from atrium.sync.send_records import send_records
from atrium.sync.send_source_files import send_source_files
from atrium.sync.served_rows import served_rows
from atrium.sync.source_files import source_files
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
    """Receive the hosted memories, then send what the server lacks of what ``index`` serves.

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
    report = SyncReport()
    # A position belongs to one server, and ``full`` recovers from one restored from a backup.
    if full or server_id != memory.server_id:
        memory.hosted_after = 0
    # First, so what a hosted session saved is here before anything is read to be sent.
    receive_hosted(connection, state, index, memory, report)
    store = open_served_index(index)
    # Everything is read here: no transaction stays open while the server is waited for.
    try:
        rows = served_rows(store, held_back)
        if source:
            files = source_files(store, state)
            # Page names listed to one server are never carried to another.
            previous = memory.pages if server_id == memory.server_id else {}
            listed, pages = read_pages(store, connection.pages, held_back, previous)
    finally:
        store.close()
    served = {job_key for job_key, _ in rows}
    memory.records = {key: entry for key, entry in memory.records.items() if key in served}
    try:
        if source:
            send_source_files(connection, files)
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
        if not source:
            pending = lacking_records(connection, pending, memory)
        send_records(connection, pending, memory, report)
    finally:
        report.held_back = sum(entry[1] == "" for entry in memory.records.values())
        memory.save()
    return report
