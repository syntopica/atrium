"""Describe the correction on file without assuming when a fact was true."""

from datetime import datetime

from atrium.context.supersession import Supersession


def claim_timeline(observed: str | None, mark: Supersession | None, as_of: datetime) -> str:
    """Compare aware instants, including the instant a correction took effect."""
    try:
        start = datetime.fromisoformat(observed or "")
        if as_of < start:
            return "not_yet_observed"
        if mark is None:
            return "no_recorded_correction"
        correction = datetime.fromisoformat(mark.at or "")
        if correction < start:
            return "unknown"
        # Earlier corrections to this target may have been replaced in the index.
        return "superseded" if as_of >= correction else "before_latest_correction"
    except (ValueError, TypeError):
        return "unknown"
