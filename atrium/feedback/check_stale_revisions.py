"""Annotate private review groups from one read-only local snapshot."""

from contextlib import closing
from typing import Any

from atrium.feedback.local_revision import local_revision
from atrium.state.state_directory import state_directory
from atrium.store.open_admitted_store import open_admitted_store
from atrium.store.read_snapshot import read_snapshot


def check_stale_revisions(groups: list[dict[str, Any]]) -> None:
    """Check original targets and active replacements without changing the ledger."""
    index = state_directory() / "index.sqlite3"
    with closing(open_admitted_store(index)) as db, read_snapshot(db):
        for group in groups:
            group["local_revision"] = local_revision(db, group["record_id"], group["source_sha256"])
            for flag in group["flags"]:
                for decision in flag["corrections"]:
                    decision["local_replacement"] = local_revision(
                        db, decision["replacement_record_id"], decision["replacement_source_sha256"]
                    )
