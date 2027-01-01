"""Aggregate immutable feedback locally without printing any identifiers."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from atrium.feedback.review_event import review_event


def activity(directory: Path) -> dict[str, Any]:
    """Count only submitted judgments, keeping citations outside the denominator."""
    ratings: Counter[str] = Counter()
    revisions: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    requests: set[str] = set()
    helpful: set[str] = set()
    irrelevant: set[str] = set()
    first: Counter[str] = Counter()
    citations = 0
    for path in directory.iterdir():
        if path.suffix != ".json":
            continue
        event = review_event(path)
        rating = event["rating"]
        if rating == "cited":
            citations += 1
            continue
        ratings[rating] += 1
        requests.add(event["request_id"])
        if rating == "helpful":
            helpful.add(event["request_id"])
        if rating == "irrelevant":
            irrelevant.add(event["request_id"])
        if event["rank"] == 1:
            first[rating] += 1
        if event["record_id"] is not None:
            revisions[event["record_id"], event["source_sha256"]][rating] += 1
    return {
        "judgments": ratings.total(),
        "ratings": dict(ratings),
        "rated_requests": len(requests),
        "requests_with_helpful": len(helpful),
        "primary_revisions": len(revisions),
        "mixed_relevance": sum(
            {"helpful", "irrelevant"} <= flags.keys() for flags in revisions.values()
        ),
        "outdated_at_one": first["outdated"],
        "outdated_revisions": sum("outdated" in flags for flags in revisions.values()),
        "repeated_outdated_revisions": sum(flags["outdated"] > 1 for flags in revisions.values()),
        "outdated_and_helpful_revisions": sum(
            {"outdated", "helpful"} <= flags.keys() for flags in revisions.values()
        ),
        "ratings_at_one": dict(first),
        "requests_with_helpful_and_irrelevant": len(helpful & irrelevant),
        "citations": citations,
    }


if __name__ == "__main__":
    try:
        print(json.dumps(activity(Path(sys.argv[1])), sort_keys=True))
    except (IndexError, OSError, ValueError, TypeError, KeyError, RecursionError):
        sys.exit("Invalid or unreadable feedback directory")
