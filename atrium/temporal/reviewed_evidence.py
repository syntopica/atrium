"""Resolve a reviewed proof without fetching future records."""

import sqlite3
from datetime import datetime
from typing import Any

from atrium.temporal.admitted_passage import admitted_passage
from atrium.temporal.evidence import Evidence
from atrium.temporal.passage import Passage


def reviewed_evidence(
    db: sqlite3.Connection,
    project: str,
    known: datetime,
    keys: dict[str, Passage],
    entry: tuple[str, dict[str, Any]],
) -> Evidence:
    """Preserve dependencies on missing references as unknown support."""
    name, row = entry
    if (
        set(row)
        != {"passage", "observed", "effective", "expires", "withdrawn", "alternatives", "reviewed"}
        or row["reviewed"] is not True
    ):
        raise ValueError
    groups = row["alternatives"]
    if not isinstance(groups, list) or any(not isinstance(group, list) for group in groups):
        raise ValueError
    dates = {
        k: datetime.fromisoformat(row[k]) if row[k] is not None else None
        for k in ("observed", "effective", "expires", "withdrawn")
    }
    observed = dates["observed"]
    key = keys[name]
    if (
        observed is not None
        and observed <= known
        and not admitted_passage(db, project, key, observed, derived=bool(groups))
    ):
        dates["effective"] = None
    return Evidence(
        key,
        observed,
        dates["effective"],
        dates["expires"],
        tuple(frozenset(keys[ref] for ref in group) for group in groups),
        dates["withdrawn"],
    )
