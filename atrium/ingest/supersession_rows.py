"""The supersessions the served registry records declare."""

from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Any

from atrium.ingest.record_identity import record_identity
from atrium.review.reviewed_role import reviewed_role


def supersession_rows(
    records: Iterable[dict[str, Any]], reviews: Mapping[str, str] = MappingProxyType({})
) -> list[tuple[str, str, str | None]]:
    """Return ``(superseded record, superseding record, when)`` for every declaration.

    When two statements supersede the same record, the later one names it: a
    reader following the mark should land on what is current, not on an
    intermediate correction. On the same instant the larger record id wins, the
    same tie rule `insert_supersession` applies.

    A hosted record declares nothing until ``reviews`` accept it.
    """
    latest: dict[str, tuple[str, str | None]] = {}
    for record in records:
        targets = record.get("supersedes") or []
        if not targets or reviewed_role(record, reviews) != "synthesis":
            continue
        by = record_identity(f"synthesis/{record['conversation_id']}", record["episode_id"])
        at = record.get("authored_at")
        for target in targets:
            current = latest.get(target)
            if current is None or (at or "", by) > (current[1] or "", current[0]):
                latest[target] = (by, at)
    return sorted((target, by, at) for target, (by, at) in latest.items())
