"""Find instants when the visible support graph can change."""

from datetime import UTC, datetime

from atrium.temporal.correction import Correction
from atrium.temporal.evidence import Evidence
from atrium.temporal.timeline_window import TimelineWindow


def change_points(
    rows: tuple[Evidence, ...],
    corrections: tuple[Correction, ...],
    window: TimelineWindow,
    start: datetime,
) -> list[datetime]:
    """Coalesce simultaneous boundaries and exclude events outside the requested interval."""
    if window.axis == "known":
        stop = window.known
        dates = [d for row in rows for d in (row.observed, row.withdrawn)]
        dates.extend(
            d
            for c in corrections
            if c.effective <= window.effective
            for d in (c.recorded, c.withdrawn)
        )
    else:
        stop = window.effective
        dates = [d for row in rows for d in (row.effective, row.expires)]
        dates.extend(c.effective for c in corrections if c.applies(stop, window.known))
    return sorted({d.astimezone(UTC) for d in dates if d is not None and start <= d <= stop})
