"""Check one assertion against the supplied source snapshot and effective time."""

from collections.abc import Mapping
from datetime import UTC, datetime

from atrium.curate.claim_timeline import claim_timeline
from atrium.curate.temporal_assertion import TemporalAssertion


def temporal_status(
    row: TemporalAssertion, as_of: datetime, source_revisions: Mapping[str, str]
) -> str:
    """Consider validity only when the original evidence is still supported."""
    if as_of.utcoffset() is None:
        raise ValueError("as_of requires a UTC offset")
    as_of = as_of.astimezone(UTC)
    revision = source_revisions.get(row.record_id)
    if not revision:
        return "source_missing"
    if revision != row.revision_sha256:
        return "revision_changed"
    timeline = claim_timeline(row.observed_at, row.supersession, as_of)
    if timeline != "no_recorded_correction":
        return timeline
    if as_of < row.valid_from:
        return "future"
    if row.expires_at is not None and as_of >= row.expires_at:
        return "expired"
    return "active"
