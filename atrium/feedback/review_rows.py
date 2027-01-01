"""Attach categories and request-specific decisions to validated feedback."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from atrium.feedback.review_event import review_event


def review_rows(
    directory: Path, corrections: dict[str, list[dict[str, Any]]], revision: list[str] | None
) -> Iterator[dict[str, Any]]:
    """Validate all files even when filtering by primary target."""
    for path in sorted(directory.iterdir()):
        if path.suffix != ".json":
            continue
        event = review_event(path)
        event["category"] = {
            "cited": "citation",
            "outdated": "staleness",
            "preferred": "preference",
            "missing": "discovery" if "found_record_id" in event else "miss",
        }.get(event["rating"], "relevance")
        event["corrections"] = corrections.get(path.name, [])
        if revision is None or revision == [event["record_id"], event["source_sha256"]]:
            yield event
