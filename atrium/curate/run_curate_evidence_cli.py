"""Read-only, metadata-only inspection of a screened claim's provenance."""

import json
import re
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from atrium.curate.claim_citation import claim_citation
from atrium.curate.write_ledger import CANDIDATES
from atrium.state.state_directory import state_directory
from atrium.store.open_admitted_store import open_admitted_store
from atrium.store.read_snapshot import read_snapshot


def run_curate_evidence_cli(index: Path, identity: str, when: str | None) -> int:
    """Emit every source for one candidate and the latest known correction."""
    state = state_directory()
    try:
        as_of = datetime.fromisoformat(when) if when is not None else datetime.now(UTC)
        if as_of.tzinfo is None or not re.fullmatch("[0-9a-f]{24}", identity):
            print("expected a candidate id and a timestamp with UTC offset", file=sys.stderr)
            return 2
        with (state / "curation" / CANDIDATES).open(encoding="utf-8") as ledger:
            for line in ledger:
                candidate = json.loads(line)
                if candidate["candidate_id"] == identity:
                    break
            else:
                print("candidate absent from the screening ledger", file=sys.stderr)
                return 1
        with closing(open_admitted_store(index)) as connection, read_snapshot(connection):
            sources = [
                claim_citation(connection, state / "synthesis", source, identity, as_of)
                for source in candidate["sources"]
            ]
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, sqlite3.Error, AttributeError):
        print(
            "could not verify the timestamp, screening ledger, registry or admitted index",
            file=sys.stderr,
        )
        return 1
    print(json.dumps({"candidate_id": identity, "as_of": as_of.isoformat(), "sources": sources}))
    return 0
