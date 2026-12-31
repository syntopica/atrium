"""Read one complete topic from a curated, indexed Brain note."""

import json
import sqlite3
from datetime import UTC, datetime
from typing import Any

from atrium.context.note_path import note_path
from atrium.feedback.unique_fields import unique_fields
from atrium.reviewed.cited_span import cited_span
from atrium.reviewed.select_review import select_review
from atrium.sql.load_sql import load_sql


def read_review(
    db: sqlite3.Connection, project: str, kind: str, note: str, topic: str
) -> dict[str, Any] | None:
    """Use one unfragmented review note and return only admitted evidence."""
    if not project or project == "*" or note_path(note) != note or not topic.strip():
        raise ValueError
    (record,) = db.execute(load_sql("context/linked_notes"), ("brain", note, 2)).fetchall()
    data = json.loads(record[1], object_pairs_hook=unique_fields)
    if (
        not isinstance(data, dict)
        or set(data) != {"kind", "topic", "entries"}
        or data["kind"] != kind
        or data["topic"] != topic
        or not isinstance(data["entries"], list)
    ):
        raise ValueError
    item = select_review(data["entries"], project, kind, datetime.now(UTC))
    if item is None:
        return None
    fields = ("choice",) if kind == "preference" else ("success", "failure", "check")
    if "stop" in item:
        fields = (*fields, "stop")
    spans = {key: cited_span(db, item[key], item["project"], kind) for key in fields}
    if kind == "procedure" and spans["success"]["text"].strip() == spans["failure"]["text"].strip():
        return None
    if "stop" in spans and any(spans["stop"] == spans[k] for k in ("success", "failure", "check")):
        raise ValueError
    return {
        "review_id": record[0],
        "review_revision": record[3],
        "scope": "global" if item["project"] == "*" else "project",
        "kind": kind,
        "evidence": spans,
    }
