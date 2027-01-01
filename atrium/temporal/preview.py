"""Read-only correction impact for an exact, reviewed dependency graph."""

from datetime import datetime

from atrium.temporal.correction import Correction
from atrium.temporal.downstream_impact import downstream_impact
from atrium.temporal.evidence import Evidence
from atrium.temporal.passage import Passage
from atrium.temporal.snapshot import snapshot


def preview(
    rows: tuple[Evidence, ...],
    correction: Correction,
    *,
    effective_at: datetime,
    known_at: datetime,
    existing: tuple[Correction, ...] = (),
) -> dict[Passage, tuple[str, str]]:
    """Limit the preview to observed downstream passages and exclude the target itself."""
    states = snapshot(
        rows,
        (*existing, correction),
        effective_at=effective_at,
        known_at=known_at,
    )
    if correction.target not in states or not correction.applies(effective_at, known_at):
        return {}
    before = snapshot(rows, existing, effective_at=effective_at, known_at=known_at)
    return downstream_impact(rows, correction.target, known_at, before, states)
