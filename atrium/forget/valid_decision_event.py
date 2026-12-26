"""Whether one ledger line is a decision this code understands."""

from collections.abc import Collection


def valid_decision_event(event: object, allowed: Collection[str]) -> bool:
    """Require an object with a nonempty ``record_id`` and an ``event`` in ``allowed``."""
    return (
        isinstance(event, dict)
        and isinstance(event.get("record_id"), str)
        and bool(event["record_id"])
        and event.get("event") in allowed
    )
