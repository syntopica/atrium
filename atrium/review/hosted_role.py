"""The index role one registry record gets from the owner's decision on it."""

from typing import Any


def hosted_role(record: dict[str, Any], state: str | None) -> str | None:
    """Return ``synthesis``, ``unreviewed`` or, for a withdrawn record, ``None``.

    Only a record with a ``writer`` came from a hosted session and waits for a
    decision; ``state`` is that decision, ``accept``, ``withdraw`` or none yet.
    """
    if "writer" not in record or state == "accept":
        return "synthesis"
    return None if state == "withdraw" else "unreviewed"
