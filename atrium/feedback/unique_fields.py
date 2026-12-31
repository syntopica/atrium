"""Reject ambiguous feedback objects during JSON decoding."""

from typing import Any


def unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Require each field to occur exactly once."""
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate feedback field")
    return fields
