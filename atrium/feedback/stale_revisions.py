"""Group explicit suspicions for private review without promoting them to facts."""

from collections import Counter, defaultdict
from collections.abc import Iterable
from typing import Any


def stale_revisions(events: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Prioritize repeated flags while keeping passage decisions on their own requests."""
    ratings: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    flags: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        rating = event["rating"]
        if rating not in ("outdated", "helpful", "irrelevant"):
            continue
        key = event["record_id"], event["source_sha256"]
        ratings[key][rating] += 1
        if rating == "outdated":
            flags[key].append(event)
    return [
        {
            "record_id": key[0],
            "source_sha256": key[1],
            "ratings": dict(ratings[key]),
            "flags": flags[key],
        }
        for key in sorted(flags, key=lambda pair: (-len(flags[pair]), pair))
    ]
