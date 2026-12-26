"""Plan, and on request perform, the moves of either re-key pass."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.latest_events import latest_events
from atrium.ingest.record_identity import record_identity
from atrium.review.decision_lock import decision_lock
from atrium.review.review_ledger_file import review_ledger_file
from atrium.review.review_states import review_states
from atrium.synthesize.backup_synthesis_records import backup_synthesis_records
from atrium.synthesize.publish_rekeyed_record import publish_rekeyed_record
from atrium.synthesize.record_path import record_path
from atrium.synthesize.rekey_decisions import rekey_decisions
from atrium.synthesize.repointed_records import repointed_records


def apply_rekey_moves(
    registry: Path, moves: Sequence[tuple[Path, dict[str, Any], dict[str, Any]]], *, apply: bool
) -> dict[str, Any]:
    """Move each ``(path, old, new)`` and carry what named the old identity.

    A destination holding different content, on disk or already claimed by an
    earlier move, is a collision: both files stay. Decisions and supersessions
    are written before any record moves, so an interrupted pass still has the
    old files to derive them from.
    """
    claimed: dict[Path, dict[str, Any]] = {}
    planned: list[tuple[Path, dict[str, Any]]] = []
    collisions: list[str] = []
    decided: dict[str, str] = {}
    renamed: dict[str, str] = {}
    for path, old, new in moves:
        destination = record_path(registry, new["job_key"])
        held = claimed.get(destination)
        if held is None and destination != path and destination.exists():
            held = json.loads(destination.read_text(encoding="utf-8"))
        index_id = f"synthesis/{old['conversation_id']}"
        before = record_identity(index_id, old["episode_id"])
        after = record_identity(index_id, new["episode_id"])
        # Collided or not, it is the same episode: a forgotten one stays forgotten.
        decided[before] = after
        if held is not None and held != new:
            collisions.append(new["job_key"])
            continue
        claimed[destination] = new
        planned.append((path, new))
        renamed[before] = after

    backup: str | None = None
    moved = len(planned)
    with decision_lock(registry.parent):
        forget, review = forget_ledger_file(), review_ledger_file()
        forgets = rekey_decisions(latest_events(forget), decided)
        states = {
            record_id: {"record_id": record_id, "event": event}
            for record_id, event in review_states(review).items()
        }
        reviews = rekey_decisions(states, decided)
        repointed = repointed_records(registry, renamed)
        if apply and (planned or repointed):
            backup = str(backup_synthesis_records(registry))
        if apply:
            append_ledger(forget, forgets)
            append_ledger(review, reviews)
            for path, record in repointed:
                publish_rekeyed_record(path, path, record)
            supersedes = {path: record["supersedes"] for path, record in repointed}
            for path, new in planned:
                record = {**new, "supersedes": supersedes[path]} if path in supersedes else new
                destination = record_path(registry, record["job_key"])
                if not publish_rekeyed_record(path, destination, record):
                    collisions.append(record["job_key"])
                    moved -= 1
    return {
        "moved": moved,
        "collided": len(collisions),
        "collisions": collisions[:10],
        "carried": len(forgets) + len(reviews),
        "repointed": len(repointed),
        "backup": backup,
    }
