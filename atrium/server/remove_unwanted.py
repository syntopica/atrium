"""Apply the forget ledger and the excluded list to everything already stored."""

import json
from pathlib import Path

from atrium.server.drop_dense_matrix import drop_dense_matrix
from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.index_conversation import index_conversation
from atrium.server.inside_folder import inside_folder
from atrium.server.read_reversible_exclusions import read_reversible_exclusions
from atrium.server.read_unwanted import read_unwanted
from atrium.server.reindex_lifted import reindex_lifted
from atrium.server.truncate_erased_log import truncate_erased_log
from atrium.server.unwanted_files import unwanted_files
from atrium.sql.load_sql import load_sql
from atrium.store.open_store import open_store


def remove_unwanted(data: Path) -> None:
    """Scan the registry once; delete the unwanted rows first, then their files.

    An erasure is done only when the write-ahead log was truncated after it; a
    busy log raises ``OSError`` so the caller tries again.

    A conversation excluded but not erased loses its rows and keeps its files.

    In that order a crash leaves the files, and the next scan finds them again.
    """
    with hold_data_lock(data):
        unwanted = read_unwanted(data)
        forgotten, excluded, _ = unwanted
        reversible = read_reversible_exclusions(data)
        doomed, incomplete = unwanted_files(data, forgotten, excluded - reversible)
        connection = open_store(data / "index.sqlite3")
        try:
            indexed = connection.execute(
                load_sql("server/affected_conversations"),
                (json.dumps(sorted(forgotten)), json.dumps(sorted(excluded))),
            )
            affected = {row[0].removeprefix("synthesis/") for row in indexed}
            for conversation_id in affected | doomed.keys():
                with connection:
                    index_conversation(data, connection, conversation_id, set(), unwanted)
            reindex_lifted(data, connection, reversible, unwanted)
            erased = frozenset(one for one in excluded - reversible if not one.startswith("#"))
            truncated = truncate_erased_log(data, connection, erased, affected)
        finally:
            connection.close()
        for paths in doomed.values():
            for path in paths:
                inside_folder(data, path).unlink()
        # A vector can spell out its text: the saved copy goes with the records.
        drop_dense_matrix(data)
        if incomplete or not truncated:
            raise OSError("removals are incomplete; retry them")
