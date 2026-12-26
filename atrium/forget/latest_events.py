"""Read the forget ledger down to the latest event of each record."""

from pathlib import Path
from typing import Any

from atrium.forget.decision_events import decision_events


def latest_events(ledger: Path) -> dict[str, dict[str, Any]]:
    """Return record id to its most recent event; an absent ledger holds none."""
    events = decision_events(ledger, ("forget", "restore"))
    return {event["record_id"]: event for event in events}
