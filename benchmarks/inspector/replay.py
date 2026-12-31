"""Run one local lexical replay from a verified standalone fixture."""

import hashlib
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from typing import Any

from benchmarks.feedback.unique_fields import unique_fields
from benchmarks.inspector.explain import explain
from benchmarks.inspector.passage import Passage


def replay(index: Path, case: dict[str, Any]) -> str:
    """Refuse an unknown snapshot or unsupported replay settings."""
    if set(case) != {"sha256", "query", "workspace", "limit", "max_chars", "passage"}:
        return "unknown"
    index = index.resolve(strict=True)
    if case["workspace"] is not None and (
        not isinstance(case["workspace"], str) or not case["workspace"].strip()
    ):
        return "unknown"
    if any(Path(str(index) + suffix).exists() for suffix in ("-wal", "-journal")):
        return "unknown"
    with index.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != case["sha256"]:
            return "unknown"
    with closing(sqlite3.connect(index.as_uri() + "?mode=ro&immutable=1", uri=True)) as connection:
        return explain(
            connection,
            case["query"],
            Passage(**case["passage"]),
            state=index.parent,
            workspace=case["workspace"],
            limit=case["limit"],
            max_chars=case["max_chars"],
        )


if __name__ == "__main__":
    try:
        print(replay(Path(sys.argv[1]), json.load(sys.stdin, object_pairs_hook=unique_fields)))
    except (
        IndexError,
        KeyError,
        TypeError,
        ValueError,
        OSError,
        sqlite3.Error,
        OverflowError,
        RecursionError,
    ):
        sys.exit("Invalid or unavailable replay fixture")
