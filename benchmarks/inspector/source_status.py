"""Check the expected revision inside the same read snapshot."""

import sqlite3
from pathlib import Path

from atrium.context.context_scope import context_scope
from atrium.session.redact_sensitive_text import redact_sensitive_text
from benchmarks.inspector.passage import Passage


def source_status(connection: sqlite3.Connection, passage: Passage, workspace: str | None) -> str:
    """Resolve the target against production scope rules."""
    scope, values = context_scope(False, workspace)
    statement = Path(__file__).with_name("source.sql").read_text().format(scope=scope)
    row = connection.execute(statement, (*values, passage.record_id)).fetchone()
    if row is None:
        return "missing_source"
    revision, text, admitted = row
    if revision != passage.revision or not 0 <= passage.start < passage.end <= len(
        redact_sensitive_text(text)
    ):
        return "unknown"
    return "eligible" if admitted else "excluded_by_scope"
