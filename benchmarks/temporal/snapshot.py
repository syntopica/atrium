"""Filter every evidence route using separate effective and observation clocks."""

from datetime import UTC, datetime

from benchmarks.inspector.passage import Passage
from benchmarks.temporal.correction import Correction
from benchmarks.temporal.evidence import Evidence
from benchmarks.temporal.resolve_support import resolve_support


def snapshot(
    rows: tuple[Evidence, ...],
    corrections: tuple[Correction, ...],
    *,
    effective_at: datetime,
    known_at: datetime,
) -> dict[Passage, str]:
    """Return review states only for observed passages, never the text of future records."""
    if effective_at.utcoffset() is None or known_at.utcoffset() is None:
        raise ValueError("Offset required")
    effective_at = effective_at.astimezone(UTC)
    known_at = known_at.astimezone(UTC)
    visible = {}
    unavailable = set()
    for row in rows:
        if row.observed is None or row.observed > known_at:
            continue
        if row.passage in visible:
            raise ValueError("Duplicate observed passage")
        visible[row.passage] = row
        if (
            (row.withdrawn and known_at >= row.withdrawn)
            or (row.effective and effective_at < row.effective)
            or (row.expires and effective_at >= row.expires)
        ):
            unavailable.add(row.passage)
    unavailable.update(
        c.target for c in corrections if c.target in visible and c.applies(effective_at, known_at)
    )
    eligible = {key: row for key, row in visible.items() if row.effective is not None}
    states = resolve_support(eligible, unavailable & eligible.keys())
    return {key: states.get(key, "unknown") for key in visible}
