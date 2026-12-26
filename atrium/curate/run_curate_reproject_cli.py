"""Refresh a claim ledger's project labels from its indexed provenance."""

import json
import sqlite3
from pathlib import Path

from atrium.curate.claim_conversations import claim_conversations
from atrium.curate.claims_ledger_path import claims_ledger_path
from atrium.curate.conversation_workspaces import conversation_workspaces
from atrium.curate.project_of_workspace import project_of_workspace
from atrium.curate.write_ledger import CANDIDATES
from atrium.server.publish_bytes_atomically import publish_bytes_atomically
from atrium.state.state_directory import state_directory


def run_curate_reproject_cli(index: Path, *, apply: bool) -> int:
    """Preview or atomically replace changed labels, retaining rows with missing sources."""
    state = state_directory()
    directory = state / "curation"
    ledger = claims_ledger_path(directory)
    candidates = directory / CANDIDATES
    if not all(path.is_file() for path in (ledger, candidates, index)):
        print("  re-projection requires an index, candidate ledger and claims ledger")
        return 1
    try:
        original = ledger.read_bytes()
        lines = original.splitlines(keepends=True)
        claims = [json.loads(line) for line in lines]
        sources = claim_conversations(candidates, {row["candidate_id"] for row in claims})
        workspaces = conversation_workspaces(index, list(set(sources.values())))
        changed = unresolved = 0
        for position, row in enumerate(claims):
            source = sources.get(row["candidate_id"])
            if source is None or source not in workspaces:
                unresolved += 1
                continue
            project = project_of_workspace(workspaces[source])
            if row.get("project") != project:
                row["project"] = project
                lines[position] = (
                    json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
                ).encode()
                changed += 1
        if changed and apply:
            if ledger.read_bytes() != original:
                print("  claims changed during re-projection; retry when extraction is idle")
                return 1
            publish_bytes_atomically(state, ledger, b"".join(lines))
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, IndexError):
        print("  could not re-project claims; check the index and both ledgers")
        return 1
    action = "updated" if apply else "would update"
    print(f"  {action} {changed} of {len(claims)} projects, {unresolved} unresolved")
    return 0
