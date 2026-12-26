"""The events a ledger needs so decisions follow records to their new identity."""

from collections.abc import Mapping
from typing import Any


def rekey_decisions(
    latest: Mapping[str, Mapping[str, Any]], renamed: Mapping[str, str]
) -> list[dict[str, Any]]:
    """Copy each old id's latest event to the new id, unless the new id has its own.

    Appended, never rewritten: a server accepts only an extension of the history.
    """
    return [
        {**latest[old], "record_id": new}
        for old, new in sorted(renamed.items())
        if old in latest and new not in latest
    ]
