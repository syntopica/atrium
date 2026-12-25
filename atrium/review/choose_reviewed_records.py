"""One record per episode, never an unreviewed one over a trusted one."""

from collections.abc import Callable, Iterable, Iterator, Mapping
from typing import Any

from atrium.review.reviewed_role import reviewed_role


def choose_reviewed_records(
    records: Iterable[dict[str, Any]],
    reviews: Mapping[str, str],
    choose: Callable[[Iterable[dict[str, Any]]], dict[str, dict[str, Any]]],
) -> dict[str, dict[str, Any]]:
    """Drop withdrawn records, ``choose``, and let the trusted ones win their episodes.

    ``choose`` picks per episode and takes the trusted records as a stream, so
    only the unreviewed ones are held: a registry does not fit in memory twice.
    """
    unreviewed: list[dict[str, Any]] = []

    def trusted() -> Iterator[dict[str, Any]]:
        for record in records:
            role = reviewed_role(record, reviews)
            if role == "synthesis":
                yield record
            elif role is not None:
                unreviewed.append(record)

    chosen = choose(trusted())
    return choose(unreviewed) | chosen
