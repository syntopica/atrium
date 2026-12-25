"""One record per episode, never an unreviewed one over a trusted one."""

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from atrium.review.reviewed_role import reviewed_role


def choose_reviewed_records(
    records: Iterable[dict[str, Any]],
    reviews: Mapping[str, str],
    choose: Callable[[list[dict[str, Any]]], dict[str, dict[str, Any]]],
) -> dict[str, dict[str, Any]]:
    """Drop withdrawn records, ``choose``, then let the trusted ones win their episodes."""
    readable = [record for record in records if reviewed_role(record, reviews) is not None]
    trusted = [record for record in readable if reviewed_role(record, reviews) == "synthesis"]
    return choose(readable) | choose(trusted)
