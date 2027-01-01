"""Evaluate support and optional downstream effects without disclosing passages."""

import re
import sqlite3
from datetime import datetime
from typing import Any, Unpack

from atrium.temporal.build_review_plan import build_review_plan
from atrium.temporal.downstream_impact import downstream_impact
from atrium.temporal.passage import Passage
from atrium.temporal.proof_graph import proof_graph
from atrium.temporal.reviewed_correction import reviewed_correction
from atrium.temporal.reviewed_evidence import reviewed_evidence
from atrium.temporal.snapshot import snapshot
from atrium.temporal.support_options import SupportOptions
from atrium.temporal.support_timeline import support_timeline
from atrium.temporal.timeline_window import TimelineWindow


def support_report(
    db: sqlite3.Connection,
    project: str,
    data: dict[str, Any],
    **options: Unpack[SupportOptions],
) -> dict[str, Any]:
    """Return only the caller's observed labels and support classifications."""
    explain, timeline = options.get("explain"), options.get("timeline")
    review_plan = options.get("review_plan", False)
    if timeline is not None and (explain is None or timeline not in ("known", "effective")):
        raise ValueError
    known = datetime.fromisoformat(data["known_at"])
    effective = datetime.fromisoformat(data["effective_at"])
    entries = data["entries"]
    if not project or any(
        not re.fullmatch("[a-z][a-z0-9_]{0,47}", name) or not isinstance(row, dict)
        for name, row in entries.items()
    ):
        raise ValueError
    keys = {name: Passage(**row["passage"]) for name, row in entries.items()}
    if len(set(keys.values())) != len(keys):
        raise ValueError
    rows = tuple(reviewed_evidence(db, project, known, keys, entry) for entry in entries.items())
    existing = tuple(reviewed_correction(item, keys) for item in data["corrections"])
    before: dict[Passage, frozenset[Passage]] = {}
    states = snapshot(
        rows,
        existing,
        effective_at=effective,
        known_at=known,
        witnesses=before if explain is not None else None,
    )
    proof = {}
    if explain is not None:
        proof["before"] = proof_graph(keys, explain, before)
    changes = {}
    plan = None
    if data["proposal"] is not None:
        proposal = reviewed_correction(data["proposal"], keys)
        after: dict[Passage, frozenset[Passage]] = {}
        proposed = snapshot(
            rows,
            (*existing, proposal),
            effective_at=effective,
            known_at=known,
            witnesses=after if explain is not None else None,
        )
        if proposal.target in states and proposal.applies(effective, known):
            changes = downstream_impact(rows, proposal.target, known, states, proposed)
            if review_plan and states[proposal.target] == "supported":
                plan = build_review_plan(db, keys, proposal.target, states, changes)
        if explain is not None:
            proof["after"] = proof_graph(keys, explain, after)
    result: dict[str, Any] = {
        "states": {name: states[key] for name, key in keys.items() if key in states},
        "impact": {name: changes[key] for name, key in keys.items() if key in changes},
    }
    if review_plan:
        result["review_plan"] = plan
    if proof:
        result["proof"] = proof
    if timeline is not None and explain is not None:
        result["timeline"] = support_timeline(
            rows, existing, keys, explain, TimelineWindow(timeline, known, effective)
        )
    return result
