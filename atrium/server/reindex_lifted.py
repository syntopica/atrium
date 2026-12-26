"""Index again what was hidden and is no longer excluded."""

import json
import sqlite3
from collections.abc import Mapping
from pathlib import Path

from atrium.server.index_conversation import index_conversation
from atrium.server.publish_bytes_atomically import publish_bytes_atomically
from atrium.server.unwanted_files import unwanted_files


def reindex_lifted(
    data: Path,
    connection: sqlite3.Connection,
    hidden: frozenset[str],
    unwanted: tuple[frozenset[str], frozenset[str], Mapping[str, str]],
) -> None:
    """Index the conversations hidden last time and not excluded now, then note ``hidden``.

    Raises:
        OSError: the registry could not be read whole; the note stays for a retry.
    """
    noted = data / "hidden-conversations.json"
    before = set(json.loads(noted.read_bytes())) if noted.exists() else set()
    if lifted := frozenset(before - unwanted[1]):
        files, incomplete = unwanted_files(data, frozenset(), lifted)
        for conversation_id, paths in files.items():
            with connection:
                job_keys = {path.stem for path in paths}
                index_conversation(data, connection, conversation_id, job_keys, unwanted)
        if incomplete:
            raise OSError("the registry was not fully readable; retry removals")
    if hidden != before:
        publish_bytes_atomically(data, noted, json.dumps(sorted(hidden)).encode())
