"""Sweep only what the export proves absent, and say when it proves nothing."""

import sqlite3
import sys
from typing import Any

from atrium.ingest.is_sweep_authoritative import is_sweep_authoritative
from atrium.ingest.sweep_archive import sweep_archive
from atrium.store.read_archive_generation import read_archive_generation
from atrium.store.write_applied_policy import write_applied_policy


def sweep_proven_archive(
    connection: sqlite3.Connection,
    manifest: dict[str, Any],
    seen_by_provider: dict[str, set[str]],
    policy: str,
) -> int:
    """Return how many records the sweep removed; the caller has validated the count.

    ``policy`` is recorded as applied only here: an export that proves nothing
    leaves the conversations it omits under whatever policy they were built with.
    """
    if not is_sweep_authoritative(manifest):
        print(
            "warning: the export declares no record count or skipped artifacts; "
            "nothing absent was removed",
            file=sys.stderr,
        )
        return 0
    baseline = read_archive_generation(connection)
    removed = sweep_archive(connection, manifest, seen_by_provider)
    write_applied_policy(connection, policy)
    # The v1 rollback clears the baseline on purpose, but never quietly.
    if baseline and not manifest.get("generationId"):
        print(
            f"warning: the export names no generation; cleared the baseline {baseline}",
            file=sys.stderr,
        )
    return removed
