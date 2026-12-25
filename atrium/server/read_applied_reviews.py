"""The review decisions the server index is built under."""

import json
from pathlib import Path


def read_applied_reviews(data: Path) -> dict[str, str] | None:
    """Return ``reviewed.json``, or ``None`` when it is missing or damaged."""
    try:
        applied = json.loads((data / "reviewed.json").read_bytes())
    except (FileNotFoundError, ValueError, RecursionError):
        return None
    if isinstance(applied, dict) and all(
        state in ("accept", "withdraw") for state in applied.values()
    ):
        return applied
    return None
