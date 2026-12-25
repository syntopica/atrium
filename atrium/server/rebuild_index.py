"""Build the index again from the pages, records and ledgers of the folder."""

import shutil
import sqlite3
from pathlib import Path

from atrium.ledger.read_record_file import read_record_file
from atrium.serve.dense_matrix_file import dense_matrix_file
from atrium.server.carry_vectors import carry_vectors
from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.index_conversation import index_conversation
from atrium.server.index_page import index_page
from atrium.server.page_files import page_files
from atrium.server.read_unwanted import read_unwanted
from atrium.store.open_store import open_store


def rebuild_index(data: Path) -> None:
    """Build beside the served index, then copy over it in one transaction.

    Readers answer from the old index until that commit, and a failure before it
    leaves the old index as it was. Writers wait, also the ones of a running
    server when this is another process. The file is never renamed: a reader's
    write-ahead log would then belong to another database.
    """
    live = data / "index.sqlite3"
    work = data / "rebuild"
    with hold_data_lock(data):
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(mode=0o700)
        try:
            conversations: dict[str, set[str]] = {}
            for path in (data / "synthesis" / "records").glob("*.json"):
                record = read_record_file(path)
                if record is not None:
                    conversations.setdefault(record["conversation_id"], set()).add(path.stem)
            unwanted = read_unwanted(data)
            rebuilt = open_store(work / "index.sqlite3")
            try:
                with rebuilt:
                    for conversation_id, job_keys in conversations.items():
                        index_conversation(data, rebuilt, conversation_id, job_keys, unwanted)
                    for page in sorted({name.split("/", 1)[1] for name in page_files(data)}):
                        index_page(data, rebuilt, page)
                if live.exists():
                    carry_vectors(rebuilt, live)
                served = sqlite3.connect(live, timeout=30)
                try:
                    rebuilt.backup(served)
                finally:
                    served.close()
                # The saved vectors may belong to records this build left out.
                dense_matrix_file(data).unlink(missing_ok=True)
            finally:
                rebuilt.close()
        finally:
            shutil.rmtree(work, ignore_errors=True)
