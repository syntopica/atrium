"""The episodes naming one file, as `atrium file-context` prints them."""

import sqlite3
from typing import Any

from atrium.context.read_supersessions import read_supersessions
from atrium.recall.file_episodes import file_episodes
from atrium.session.redact_sensitive_text import redact_sensitive_text


def rendered_file_episodes(
    connection: sqlite3.Connection, workspace: str, phrase: str, limit: int
) -> list[dict[str, Any]]:
    """Return them newest first, each with the mark of the statement that replaced it.

    The correction need not name the file and so may not be among them.
    """
    hits = file_episodes(connection, workspace, phrase, limit)
    marks = read_supersessions(connection, [hit.record_id for hit in hits])
    return [
        {
            "record_id": hit.record_id,
            "conversation_id": hit.conversation_id,
            "authored_at": hit.authored_at,
            "text": redact_sensitive_text(hit.text),
            "superseded_by": marks[hit.record_id].superseded_by if hit.record_id in marks else None,
            "superseded_at": marks[hit.record_id].at if hit.record_id in marks else None,
        }
        for hit in hits
    ]
