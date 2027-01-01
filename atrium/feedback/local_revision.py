"""Compare a feedback reference without retrieving passage text."""

import sqlite3

from atrium.context.trust_for_role import trust_for_role
from atrium.sql.load_sql import load_sql


def local_revision(db: sqlite3.Connection, record: str, revision: str) -> dict[str, str]:
    """Only attach provenance for the exact revision the reviewer requested."""
    row = db.execute(load_sql("context/revision_metadata"), (record,)).fetchone()
    if row is None:
        return {"status": "absent"}
    if row[0] != revision:
        return {"status": "different"}
    return {"status": "exact", "trust": trust_for_role(row[1])}
