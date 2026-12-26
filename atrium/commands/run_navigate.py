"""Render selected curated note excerpts for an explicit CLI request."""

import json
import sqlite3
import sys
from argparse import Namespace

from atrium.navigate.navigate import navigate
from atrium.review.escaped_text import escaped_text


def run_navigate(args: Namespace) -> int:
    """Return CLI success only after receiving a valid navigation response."""
    try:
        answer = navigate(
            args.index, args.query, args.project, provider=args.provider, thorough=args.thorough
        )
    except (RuntimeError, ValueError) as error:
        print(escaped_text(str(error)), file=sys.stderr)
        return 1
    except (OSError, sqlite3.Error):
        print("could not read the navigation index", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(answer, ensure_ascii=False))
    elif not answer["evidence"]:
        print("  no matching curated pages")
    else:
        for rank, hit in enumerate(answer["evidence"], 1):
            print(f"  [{rank}] {escaped_text(hit['note_path'])} {escaped_text(hit['title'])}")
            print(f"      {escaped_text(' '.join(hit['text'].split()))}")
    return 0
