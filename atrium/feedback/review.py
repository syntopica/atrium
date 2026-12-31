"""Stream private review candidates without changing retrieval."""

import argparse
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from atrium.feedback.passage_history import passage_history
from atrium.feedback.review_event import review_event


def review(argv: list[str] | None = None) -> int:
    """Emit one JSON line per vote, keeping repeated suspicions independent."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--decisions", type=Path)
    parser.add_argument("--as-of", metavar="DATE")
    args = parser.parse_args(argv)
    try:
        cutoff = date.fromisoformat(args.as_of) if args.as_of else datetime.now(UTC).date()
        if args.as_of is not None and args.as_of != cutoff.isoformat():
            raise ValueError
        corrections = (
            passage_history(args.directory, args.decisions, cutoff) if args.decisions else {}
        )
        for path in sorted(args.directory.iterdir()):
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
            print(json.dumps(event, sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        print("Invalid or unreadable review input", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(review())
