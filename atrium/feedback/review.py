"""Stream private review candidates without changing retrieval."""

import argparse
import json
import re
import sqlite3
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from atrium.feedback.check_stale_revisions import check_stale_revisions
from atrium.feedback.passage_history import passage_history
from atrium.feedback.review_rows import review_rows
from atrium.feedback.stale_revisions import stale_revisions
from atrium.feedback.valid_revision import valid_revision
from atrium.store.erasure_unfinished_error import ErasureUnfinishedError
from atrium.store.incompatible_index_error import IncompatibleIndexError


def review(argv: list[str] | None = None) -> int:
    """Emit individual votes or grouped flags with optional local revision checks."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--decisions", type=Path)
    parser.add_argument("--as-of", metavar="DATE")
    parser.add_argument(
        "--stale", action="store_true", help="Group outdated flags by exact revision"
    )
    parser.add_argument(
        "--revision",
        nargs=2,
        metavar=("RECORD_ID", "SOURCE_SHA256"),
        help="Select an exact primary target",
    )
    parser.add_argument(
        "--check-index",
        action="store_true",
        help="Check --stale references against the local index",
    )
    args = parser.parse_args(argv)
    if args.check_index and not args.stale:
        print("--check-index requires --stale", file=sys.stderr)
        return 1
    try:
        if args.revision and (
            not re.fullmatch("[0-9a-f]{64}", args.revision[0])
            or not valid_revision(args.revision[1])
        ):
            raise ValueError
        cutoff = date.fromisoformat(args.as_of) if args.as_of else datetime.now(UTC).date()
        if args.as_of is not None and args.as_of != cutoff.isoformat():
            raise ValueError
        corrections = (
            passage_history(args.directory, args.decisions, cutoff) if args.decisions else {}
        )
        rows = review_rows(args.directory, corrections, args.revision)
        groups = stale_revisions(rows) if args.stale else None
        if args.check_index and groups is not None:
            try:
                check_stale_revisions(groups)
            except (
                sqlite3.Error,
                ErasureUnfinishedError,
                IncompatibleIndexError,
                OSError,
                ValueError,
            ):
                print("Local index unavailable for revision checks", file=sys.stderr)
                return 1
        for event in groups if groups is not None else rows:
            print(json.dumps(event, sort_keys=True))
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        RecursionError,
    ):
        print("Invalid or unreadable review input", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(review())
