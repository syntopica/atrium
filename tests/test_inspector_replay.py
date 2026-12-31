"""Exercise the stdin-only inspector against a standalone snapshot."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from contextlib import closing

from context_corpus import corpus as corpus  # noqa: PLC0414

from benchmarks.inspector.replay import replay


def test_frozen_inspection(corpus, tmp_path):
    connection, project, _, _ = corpus
    snapshot = tmp_path / "fixture.sqlite3"
    with closing(sqlite3.connect(snapshot)) as target:
        connection.backup(target)
    case = {
        "sha256": hashlib.sha256(snapshot.read_bytes()).hexdigest(),
        "query": "routing",
        "workspace": str(project),
        "limit": 8,
        "max_chars": 1000,
        "passage": {"record_id": "other", "revision": "a" * 64, "start": 0, "end": 2},
    }
    result = subprocess.run(
        [sys.executable, "-m", "benchmarks.inspector.replay", str(snapshot)],
        input=json.dumps(case),
        text=True,
        capture_output=True,
        check=True,
    )
    assert result.stdout == "excluded_by_scope\n"
    assert result.stderr == ""
    assert replay(snapshot, {**case, "sha256": "0" * 64}) == "unknown"
    assert replay(snapshot, {**case, "lane": "dense"}) == "unknown"
    assert hashlib.sha256(snapshot.read_bytes()).hexdigest() == case["sha256"]
