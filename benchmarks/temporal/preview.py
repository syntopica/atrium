"""Read-only correction impact for an exact, reviewed dependency graph."""

from datetime import datetime

from benchmarks.inspector.passage import Passage
from benchmarks.temporal.correction import Correction
from benchmarks.temporal.evidence import Evidence
from benchmarks.temporal.snapshot import snapshot


def preview(
    rows: tuple[Evidence, ...],
    correction: Correction,
    *,
    effective_at: datetime,
    known_at: datetime,
    existing: tuple[Correction, ...] = (),
) -> dict[Passage, tuple[str, str]]:
    """Limit the preview to observed downstream passages and exclude the target itself."""
    states = snapshot(rows, (*existing, correction), effective_at=effective_at, known_at=known_at)
    if correction.target not in states or not correction.applies(effective_at, known_at):
        return {}
    before = snapshot(rows, existing, effective_at=effective_at, known_at=known_at)
    affected = {correction.target}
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
        if key != correction.target and key in affected
    }
