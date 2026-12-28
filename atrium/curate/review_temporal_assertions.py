"""Offline review of explicitly scoped, single-valued properties at one instant."""

from collections.abc import Iterable, Mapping
from datetime import UTC, datetime

from atrium.curate.temporal_assertion import TemporalAssertion
from atrium.curate.temporal_finding import TemporalFinding
from atrium.curate.temporal_status import temporal_status


def review_temporal_assertions(
    assertions: Iterable[TemporalAssertion],
    *,
    as_of: datetime,
    source_revisions: Mapping[str, str],
) -> list[TemporalFinding]:
    """Group exact duplicates and flag every competing value without choosing a winner."""
    if as_of.utcoffset() is None:
        raise ValueError("as_of requires a UTC offset")
    instant = as_of.astimezone(UTC)
    groups: dict[
        tuple[tuple[str, str, str, str], str, datetime, datetime | None, str],
        set[TemporalAssertion],
    ] = {}
    active: dict[tuple[str, str, str, str], set[str]] = {}
    for row in assertions:
        status = temporal_status(row, instant, source_revisions)
        if status == "active":
            active.setdefault(row.key, set()).add(row.value)
        start = row.valid_from.astimezone(UTC)
        end = row.expires_at.astimezone(UTC) if row.expires_at is not None else None
        groups.setdefault((row.key, row.value, start, end, status), set()).add(row)
    return [
        TemporalFinding(
            "conflict" if status == "active" and len(active[key]) > 1 else status,
            frozenset(rows),
        )
        for (key, _, _, _, status), rows in groups.items()
    ]
