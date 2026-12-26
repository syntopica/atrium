"""Every decision of a ledger, refusing one that cannot be fully understood."""

from collections.abc import Collection
from pathlib import Path
from typing import Any

from atrium.forget.ledger_events import ledger_events
from atrium.forget.valid_decision_event import valid_decision_event


def decision_events(ledger: Path, allowed: Collection[str]) -> list[dict[str, Any]]:
    """Return the events, oldest first.

    Raises:
        ValueError: a complete line is not a known decision. Skipping it would
            act on a history that may have said to forget or withdraw a record.
    """
    events = ledger_events(ledger)
    for number, event in enumerate(events, 1):
        if not valid_decision_event(event, allowed):
            raise ValueError(f"{ledger}:{number} is not a decision this version understands")
    return events
