"""Evaluate support and optional downstream effects without disclosing passages."""

import re
import sqlite3
from datetime import datetime
from typing import Any

from atrium.temporal.passage import Passage
from atrium.temporal.preview import preview
from atrium.temporal.reviewed_correction import reviewed_correction
from atrium.temporal.reviewed_evidence import reviewed_evidence
from atrium.temporal.snapshot import snapshot


def support_report(db: sqlite3.Connection, project: str, data: dict[str, Any]) -> dict[str, Any]:
    """Return only the caller's observed labels and support classifications."""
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
    states = snapshot(rows, existing, effective_at=effective, known_at=known)
    changes = {}
    if data["proposal"] is not None:
        proposal = reviewed_correction(data["proposal"], keys)
        changes = preview(rows, proposal, effective_at=effective, known_at=known, existing=existing)
    return {
        "states": {name: states[key] for name, key in keys.items() if key in states},
        "impact": {name: changes[key] for name, key in keys.items() if key in changes},
    }
