"""Apply the forget ledger and the excluded list to everything already stored."""

from pathlib import Path

from atrium.ingest.record_identity import record_identity
from atrium.ingest.supersession_rows import supersession_rows
from atrium.ledger.read_record_file import read_record_file
from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.index_conversation import index_conversation
from atrium.server.inside_folder import inside_folder
from atrium.server.read_unwanted import read_unwanted
from atrium.store.open_store import open_store
from atrium.store.replace_supersessions import replace_supersessions


def remove_unwanted(data: Path) -> None:
    """Scan the registry once; delete the unwanted rows first, then their files.

    In that order a crash leaves the files, and the next scan finds them again.
    """
    with hold_data_lock(data):
        unwanted = forgotten, excluded = read_unwanted(data)
        doomed: dict[str, list[Path]] = {}
        declaring = []
        for path in (data / "synthesis" / "records").glob("*.json"):
            record = read_record_file(path)
            if record is None:
                continue
            conversation_id = record["conversation_id"]
            record_id = record_identity(f"synthesis/{conversation_id}", record["episode_id"])
            if record_id in forgotten or conversation_id in excluded:
                doomed.setdefault(conversation_id, []).append(path)
            elif record.get("supersedes"):
                declaring.append(record)
        connection = open_store(data / "index.sqlite3")
        try:
            for conversation_id in doomed:
                with connection:
                    index_conversation(data, connection, conversation_id, set(), unwanted)
            with connection:
                replace_supersessions(connection, supersession_rows(declaring))
        finally:
            connection.close()
        for paths in doomed.values():
            for path in paths:
                inside_folder(data, path).unlink()
