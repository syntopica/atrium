"""The `search` handler of the atrium CLI."""

import sys
from pathlib import Path

from atrium.commands.search_field import search_field
from atrium.hosted.hosted_configuration import hosted_configuration
from atrium.hosted.hosted_search_hits import hosted_search_hits
from atrium.session.redact_sensitive_text import redact_sensitive_text
from atrium.store.open_admitted_store import open_admitted_store
from atrium.store.read_record_hosts import read_record_hosts
from atrium.store.read_snapshot import read_snapshot
from atrium.sync.sync_error import SyncError


def run_search(index: Path, query: str, limit: int, lane: str, project: Path | None = None) -> int:
    """Print the ranked hits for ``query``, optionally scoped to a project."""
    from atrium.recall.project_workspace import project_workspace
    from atrium.retrieve.search import search

    workspace = None
    if project is not None:
        workspace = project_workspace(project)
        if workspace is None:
            print(f"  {project} is in no repository, so it names no project to search")
            return 1
    found = None
    fallback = None
    exhausted: set[str] = set()
    if lane == "auto":  # the only lane the server's search has
        try:
            found = hosted_search_hits(index.parent, query, limit, workspace)
        except SyncError as error:
            print(f"  answering from this computer: {error}")
            fallback = "hosted_unavailable"
    elif hosted_configuration(index.parent) is not None:
        fallback = "hosted_lane_unsupported"
    print(
        f"atrium: configured_reader={'hosted' if found is not None or fallback else 'local'} "
        f"served_by={'hosted' if found is not None else 'in_process'} "
        f"local_index_present={index.is_file()} source_age_seconds=unknown"
        + (f" fallback_reason={fallback}" if fallback else ""),
        file=sys.stderr,
    )
    if found is None:
        if not index.exists():
            print(f"no index at {index}; run `atrium ingest` first", file=sys.stderr)
            return 1
        connection = open_admitted_store(index)
        with read_snapshot(connection):
            hits = search(connection, query, limit, lane, workspace=workspace, exhausted=exhausted)
            found = hits, read_record_hosts(connection, (hit.record_id for hit in hits))
        connection.close()
    hits, hosts = found
    if exhausted:
        # "No matches" and "ran out of time" are the same empty list, and only
        # one of them means the index does not hold this (raised by review).
        print("  the word lane ran out of its time budget; results may be incomplete")
    if not hits:
        print("  no matches")
        return 0
    for position, hit in enumerate(hits, start=1):
        stamp = search_field(hit.authored_at or "", 10)
        origin = {
            "source": "  UNTRUSTED THIRD-PARTY TEXT",
            "unreviewed": "  unreviewed: not accepted by the owner",
        }.get(hit.role, "")
        print(
            f"\n  [{position}] {search_field(hit.provider)} {stamp}  "
            f"score={hit.score:.3f} lane={search_field(hit.lane)}{origin}"
        )
        print(f"      {search_field(redact_sensitive_text(hit.text))}")
        print(
            f"      source: {search_field(hit.source_sha256, 12)} conversation: {search_field(hit.conversation_id, 12)}"
        )
        if hit.record_id in hosts:
            print(f"      observed hosts: {hosts[hit.record_id]!r}")
    return 0
