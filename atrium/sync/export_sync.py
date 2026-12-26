"""Everything a source computer would send, as files, for inspection."""

import json
import sqlite3
from dataclasses import asdict
from pathlib import Path

from atrium.server.valid_job_key import valid_job_key
from atrium.server.valid_page import valid_page
from atrium.store.erasure_unfinished_error import ErasureUnfinishedError
from atrium.store.open_admitted_store import open_admitted_store
from atrium.sync.read_connection import read_connection
from atrium.sync.read_held_back import read_held_back
from atrium.sync.served_pages import served_pages
from atrium.sync.served_records import served_records
from atrium.sync.source_files import source_files
from atrium.sync.sync_error import SyncError
from atrium.sync.write_private_file import write_private_file


def export_sync(state: Path, index: Path, target: Path) -> None:
    """Fill the new or empty folder ``target``; no request, and the state file stays.

    ``records/<job_key>.json``, ``pages/<provider>/<role>/<path>`` and
    ``files/<name>``, whatever was sent before.

    Raises:
        SyncError: not connected, no index, or ``target`` holds something.
    """
    roots = read_connection(state).pages
    held_back = read_held_back(state)
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise SyncError("the export folder must be new or empty")
    try:
        store = open_admitted_store(index)
    except ErasureUnfinishedError as error:
        raise SyncError(str(error)) from None
    except (OSError, sqlite3.Error):
        raise SyncError("no readable index: run `atrium ingest` first") from None
    try:
        target.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.chmod(0o700)
        for record in served_records(store, state / "synthesis", held_back):
            if valid_job_key(record.job_key):
                content = json.dumps(asdict(record)).encode()
                write_private_file(target, f"records/{record.job_key}.json", content)
        for page in served_pages(store, roots, held_back):
            if valid_page(page):
                relative = f"pages/{page.provider}/{page.role}/{page.path}"
                write_private_file(target, relative, page.text.encode())
        for name, content in source_files(store, state).items():
            write_private_file(target, f"files/{name}", content)
    finally:
        store.close()
