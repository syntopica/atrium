"""Match only the admitted failure interval of a reviewed procedure."""

import sqlite3
from datetime import datetime

from atrium.reviewed.review_document import review_document
from atrium.reviewed.review_evidence import review_evidence
from atrium.session.redact_sensitive_text import redact_sensitive_text


def failure_match(
    db: sqlite3.Connection, project: str, text: str, phrase: str, now: datetime
) -> str | None:
    """Return a safe topic selector, never the matched passage."""
    data = review_document(text)
    if data["kind"] != "procedure":
        return None
    topic: str = data["topic"]
    review = review_evidence(db, project, "procedure", data["entries"], now)
    if review is None:
        return None
    failure = review["evidence"]["failure"]["text"]
    if phrase not in " ".join(failure.casefold().split()):
        return None
    if redact_sensitive_text(topic) != topic:
        raise ValueError
    return topic
