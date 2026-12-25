"""The owner's latest decision on each hosted record."""

from pathlib import Path

from atrium.forget.ledger_events import ledger_events


def review_states(ledger: Path) -> dict[str, str]:
    """Return record id to ``accept`` or ``withdraw``, whichever came last.

    A line that is not a decision is skipped: it can only leave a record
    unreviewed, and the server stores the file as the source sent it.
    """
    return {
        event["record_id"]: event["event"]
        for event in ledger_events(ledger)
        if isinstance(event.get("record_id"), str) and event.get("event") in ("accept", "withdraw")
    }
