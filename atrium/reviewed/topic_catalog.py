"""Group selectors without electing a winner between different review notes."""

import sqlite3
from collections import defaultdict
from typing import Any

from atrium.reviewed.review_matches import review_matches


def topic_catalog(
    db: sqlite3.Connection, project: str, directory: str, page: int
) -> dict[str, Any]:
    """Group only within a single page and retain every eligible note revision."""
    result = review_matches(db, project, directory, page)
    groups = defaultdict(list)
    for match in result.pop("matches"):
        groups[match.pop("kind"), match.pop("topic")].append(match)
    result["topics"] = [
        {"kind": kind, "topic": topic, "reviews": items}
        for (kind, topic), items in sorted(groups.items())
    ]
    return result
