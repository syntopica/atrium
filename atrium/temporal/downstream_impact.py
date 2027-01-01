"""Compare observed descendants across two support snapshots."""

from datetime import datetime

from atrium.temporal.evidence import Evidence
from atrium.temporal.passage import Passage


def downstream_impact(
    rows: tuple[Evidence, ...],
    target: Passage,
    known_at: datetime,
    before: dict[Passage, str],
    states: dict[Passage, str],
) -> dict[Passage, tuple[str, str]]:
    """Include unchanged classifications when an alternative can preserve support."""
    affected = {target}
    while True:
        children = {
            row.passage
            for row in rows
            if row.passage in states
            and row.observed is not None
            and row.observed <= known_at
            and any(group & affected for group in row.alternatives)
        }
        if children <= affected:
            break
        affected.update(children)
    return {
        key: (before[key], value)
        for key, value in states.items()
        if key != target and key in affected
    }
