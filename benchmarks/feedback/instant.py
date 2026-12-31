"""Read comparable timestamps."""

from datetime import datetime


def instant(value: str) -> datetime:
    """Reject ambiguous local times."""
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        raise ValueError("Timezone required")
    return moment
