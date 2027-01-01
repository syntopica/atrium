"""Serve experimental reads without contacting a hosted reader."""

import json
import sqlite3
import sys
from argparse import Namespace
from contextlib import closing
from pathlib import Path

from atrium.context.require_workspace import require_workspace
from atrium.reviewed.backlinks import backlinks
from atrium.reviewed.dependency_suggestions import dependency_suggestions
from atrium.reviewed.find_mistakes import find_mistakes
from atrium.reviewed.follow_path import follow_path
from atrium.reviewed.read_review import read_review
from atrium.reviewed.review_selector import ReviewSelector
from atrium.reviewed.topic_catalog import topic_catalog
from atrium.store.erasure_unfinished_error import ErasureUnfinishedError
from atrium.store.incompatible_index_error import IncompatibleIndexError
from atrium.store.open_admitted_store import open_admitted_store
from atrium.store.read_snapshot import read_snapshot
from atrium.temporal.read_inventory import read_inventory
from atrium.temporal.support_report import support_report


def run_local_read(args: Namespace, state: Path) -> int:
    """Keep admission and lookup errors free of private input."""
    try:
        if args.command == "context-plus":
            from atrium.commands.run_context_plus import run_context_plus

            return run_context_plus(args, state)
        inventory = read_inventory(sys.stdin) if args.command == "support" else None
        phrase = None
        if args.command == "mistakes":
            phrase = sys.stdin.read(502) if args.all_lines else sys.stdin.readline(502)
        with closing(open_admitted_store(args.index)) as db, read_snapshot(db):
            if inventory is not None:
                result = support_report(
                    db,
                    require_workspace(args.project) or "",
                    inventory,
                    explain=args.explain,
                    timeline=args.timeline,
                    review_plan=args.review_plan,
                )
            elif phrase is not None:
                result = find_mistakes(
                    db, require_workspace(args.project) or "", args.directory, phrase, args.page
                )
            elif args.command == "topics":
                result = topic_catalog(
                    db, require_workspace(args.project) or "", args.directory, args.page
                )
            elif args.command == "backlinks":
                destination = (args.record_id, args.revision)
                result = backlinks(db, destination, args.directory, args.page, args.source)
                if args.suggest:
                    result["suggestions"] = dependency_suggestions(db, destination, result)
            elif args.command == "follow":
                result = follow_path(
                    db, (args.parent, args.revision), args.via, args.target, args.page
                )
            else:
                project = require_workspace(args.project)
                result = {
                    "review": read_review(
                        db,
                        project or "",
                        ReviewSelector(args.kind, args.note, args.topic, args.revision),
                    )
                }
    except (
        ValueError,
        TypeError,
        KeyError,
        RecursionError,
        OSError,
        sqlite3.Error,
        IncompatibleIndexError,
        ErasureUnfinishedError,
    ):
        print(json.dumps({"error": "local_evidence_unavailable"}))
        return 1
    print(json.dumps({"requires_live_verification": True, **result}))
    return 0
