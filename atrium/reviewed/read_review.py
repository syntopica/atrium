"""Read one complete topic from a curated, indexed Brain note."""

import sqlite3
from datetime import UTC, datetime
from typing import Any

from atrium.context.note_path import note_path
from atrium.reviewed.review_document import review_document
from atrium.reviewed.review_evidence import review_evidence
from atrium.reviewed.review_selector import ReviewSelector
from atrium.sql.load_sql import load_sql


def read_review(
    db: sqlite3.Connection,
    project: str,
    selector: ReviewSelector,
) -> dict[str, Any] | None:
    """Use one unfragmented review note and return only admitted evidence."""
    kind, note, topic = selector.kind, selector.note, selector.topic
    if not project or project == "*" or note_path(note) != note or not topic.strip():
        raise ValueError
    (record,) = db.execute(load_sql("context/linked_notes"), ("brain", note, 2)).fetchall()
    if selector.revision is not None and selector.revision != record[3]:
        raise ValueError
    data = review_document(record[1])
    if data["kind"] != kind or data["topic"] != topic:
        raise ValueError
    review = review_evidence(db, project, kind, data["entries"], datetime.now(UTC))
    if review is None:
        return None
    return {"review_id": record[0], "review_revision": record[3], **review}
