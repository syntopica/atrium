"""Read the forget ledger down to the latest event of each record."""

from pathlib import Path
from typing import Any

from atrium.forget.ledger_events import ledger_events


def latest_events(ledger: Path) -> dict[str, dict[str, Any]]:
    """Return record id to its most recent event; an absent ledger holds none."""
    return {event["record_id"]: event for event in ledger_events(ledger)}
