"""Compare the local and hosted evidence without printing any question or source."""

import argparse
import getpass
import json
import os
import re
import sys
from contextlib import redirect_stderr, redirect_stdout
from functools import partial
from pathlib import Path

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from atrium.state.state_directory import state_directory
from atrium.sync.check_server_url import check_server_url
from atrium.sync.connection import Connection
from atrium.sync.stored_connection import stored_connection
from benchmarks.acceptance.compare_answers import compare_answers
from benchmarks.acceptance.local_context import local_context
from benchmarks.acceptance.remote_context import remote_context


def main(argv: list[str] | None = None) -> int:
    """Print counts and times. Return 2 for an invalid baseline or unreadable input."""
    parser = argparse.ArgumentParser(description=__doc__, prog="compare_server.py")
    parser.add_argument("labels", type=Path)
    parser.add_argument("url", nargs="?")
    parser.add_argument("--parallel", type=int, choices=(1, 2), default=1)
    try:
        with Path(os.devnull).open("w") as quiet, redirect_stderr(quiet):
            args = parser.parse_args(argv)
            rows = [
                json.loads(line)
                for line in args.labels.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            url = args.url or stored_connection(state_directory())[0]
            if not rows or not url:
                raise ValueError
            key = os.environ.get("ATRIUM_SERVER_KEY") or (
                getpass.getpass("Read key: ") if sys.stdin.isatty() else sys.stdin.readline()
            )
            if not re.fullmatch(r"[A-Za-z0-9._~+/=-]{1,512}", key.strip()):
                raise ValueError
            connection = Connection(check_server_url(url), key.strip(), {})
            with redirect_stdout(quiet):
                result = compare_answers(
                    rows, local_context, partial(remote_context, connection), args.parallel
                )
    except SystemExit as error:
        return 2 if error.code else 0
    except Exception:
        print("Invalid input, connection settings or local reference.", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    max_losses = 2
    latency_budget = {1: 5, 2: 8}
    return int(
        result["lost"] > max_losses
        or result["p95_seconds"] > latency_budget[args.parallel]
        or result["errors"] == result["questions"]
    )


if __name__ == "__main__":
    sys.exit(main())
