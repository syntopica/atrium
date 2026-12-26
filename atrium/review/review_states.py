"""The owner's latest decision on each hosted record."""

from pathlib import Path

from atrium.forget.decision_events import decision_events


def review_states(ledger: Path) -> dict[str, str]:
    """Return record id to ``accept`` or ``withdraw``, whichever came last.

    A line that is not a decision raises: skipping it could leave accepted a
    record that a later line took back.
    """
    return {
        event["record_id"]: event["event"]
        for event in decision_events(ledger, ("accept", "withdraw"))
    }
