"""The `connect` handler of the atrium CLI."""

import getpass
import os
import sys
from argparse import Namespace
from pathlib import Path

from atrium.sync.connect import connect
from atrium.sync.stored_pages import stored_pages
from atrium.sync.sync_error import SyncError


def run_connect(args: Namespace, state: Path) -> int:
    """Read the key, ask the server and store the connection."""
    roots = {}
    for given in args.pages:
        provider, _, folder = given.partition("=")
        if not provider or not folder:
            print("connect: --pages takes PROVIDER=DIR", file=sys.stderr)
            return 1
        roots[provider] = Path(folder)
    key = None
    if not os.environ.get("ATRIUM_SERVER_KEY", "").strip():
        typed = getpass.getpass("key: ") if sys.stdin.isatty() else sys.stdin.readline()
        key = typed.strip() or None
    try:
        connect(state, args.url, key, roots)
    except SyncError as error:
        print(f"connect: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"connect: {error.strerror or type(error).__name__}", file=sys.stderr)
        return 1
    print("connected")
    kept = {} if roots else stored_pages(state)
    if kept:
        print(f"kept the page folders of: {', '.join(sorted(kept))}")
    return 0
