"""Classify one reviewed interval at the time of the request."""

from datetime import datetime
from typing import Any


def review_window(row: dict[str, Any], now: datetime) -> str:
    """Unknown effective dates block fallback. Endpoints are exclusive."""
    dates = {}
    for field in ("observed", "effective", "expires", "withdrawn"):
        raw = row[field]
        if raw is not None:
            date = datetime.fromisoformat(raw)
            if date.utcoffset() is None:
                raise ValueError
            dates[field] = date
    if "expires" in dates and ("effective" not in dates or dates["expires"] <= dates["effective"]):
        raise ValueError
    if "withdrawn" in dates and dates["withdrawn"] < dates["observed"]:
        raise ValueError
    if dates["observed"] > now or any(
        dates[k] <= now for k in ("withdrawn", "expires") if k in dates
    ):
        return "inactive"
    if "effective" not in dates:
        return "unknown"
    return "active" if dates["effective"] <= now else "inactive"
