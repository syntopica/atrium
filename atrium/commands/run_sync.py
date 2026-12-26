"""The `sync` handler of the atrium CLI."""

import sqlite3
import sys
from argparse import Namespace
from pathlib import Path

from atrium.sync.export_sync import export_sync
from atrium.sync.run_sync_pass import run_sync_pass
from atrium.sync.sync_error import SyncError
from atrium.sync.sync_lock import sync_lock


def run_sync(args: Namespace, state: Path) -> int:
    """Run one pass, or export it; a second pass at the same time only says so."""
    try:
        if args.export:
            export_sync(state, args.index, args.export)
            return 0
        try:
            lock = sync_lock(state)
        except BlockingIOError:
            print("sync: another sync is already running", file=sys.stderr)
            return 0
        with lock:
            report = run_sync_pass(
                state,
                args.index,
                confirm_removal=args.confirm_removal,
                full=args.full,
                limit=args.limit,
            )
    except (SyncError, sqlite3.Error) as error:
        print(f"sync: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        # The reason only: a path can carry the title of a page.
        print(f"sync: {error.strerror or type(error).__name__}", file=sys.stderr)
        return 1
    print(
        f"sent {report.sent} records and {report.pages_sent} pages, "
        f"removed {report.pages_removed} pages, received {report.received}"
    )
    if report.pages_held:
        print(f"kept on the server, their folder is not mapped here: {report.pages_held} pages")
    if report.refused:
        reasons = ", ".join(f"{reason} {count}" for reason, count in sorted(report.refused.items()))
        print(f"refused: {reasons}")
    if report.held_back:
        print(f"held back by redaction: {report.held_back}")
    return 0
