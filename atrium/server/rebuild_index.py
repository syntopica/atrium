"""Build the index again from the pages, records and ledgers of the folder."""

import sqlite3
from pathlib import Path

from atrium.server.carry_vectors import carry_vectors
from atrium.server.drop_dense_matrix import drop_dense_matrix
from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.index_conversation import index_conversation
from atrium.server.index_page import index_page
from atrium.server.note_hosted import note_hosted
from atrium.server.page_files import page_files
from atrium.server.read_unwanted import read_unwanted
from atrium.server.rebuild_directory import rebuild_directory
from atrium.server.require_private_data import require_private_data
from atrium.server.scan_rebuild_records import scan_rebuild_records
from atrium.server.server_settings import ServerSettings
from atrium.store.open_store import open_store


def rebuild_index(data: Path) -> int:
    """Build beside the served index, then copy over it in one transaction.

    Readers answer from the old index until that commit, and a failure before it
    leaves the old index as it was. Writers wait, also the ones of a running
    server when this is another process. The file is never renamed: a reader's
    write-ahead log would then belong to another database.
    """
    ServerSettings.read(data)
    require_private_data(data)
    live = data / "index.sqlite3"
    with hold_data_lock(data), rebuild_directory(data) as work:
        conversations, hosted, damaged = scan_rebuild_records(data)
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
            note_hosted(data, hosted)
            for path in damaged:
                target = path.with_name(path.name + ".damaged")
                if target.exists():
                    raise FileExistsError("a prior damaged copy needs inspection")
                path.rename(target)
            if not live.exists():
                live.touch(mode=0o600, exist_ok=False)
            served = sqlite3.connect(live, timeout=30)
            try:
                rebuilt.backup(served)
            finally:
                served.close()
            # The saved vectors may belong to records this build left out.
            require_private_data(data)
            drop_dense_matrix(data)
            (data / "unindexed.json").unlink(missing_ok=True)
            return len(damaged)
        finally:
            rebuilt.close()
