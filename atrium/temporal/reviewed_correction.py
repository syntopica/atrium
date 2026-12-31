"""Bind one explicit invalidation to its reviewed passage."""

from datetime import datetime
from typing import Any

from atrium.temporal.correction import Correction
from atrium.temporal.passage import Passage


def reviewed_correction(data: dict[str, Any], keys: dict[str, Passage]) -> Correction:
    """Decode correction boundaries independently of observation dates."""
    if not isinstance(data, dict) or set(data) != {"target", "effective", "recorded", "withdrawn"}:
        raise ValueError
    return Correction(
        keys[data["target"]],
        datetime.fromisoformat(data["effective"]),
        datetime.fromisoformat(data["recorded"]),
        datetime.fromisoformat(data["withdrawn"]) if data["withdrawn"] is not None else None,
    )
