"""Collect every retirement named by each candidate."""

from atrium.context.is_outdated_mention import is_outdated_mention
from atrium.context.names_retirement import names_retirement
from atrium.context.retirement import Retirement
from atrium.retrieve.hit import Hit


def retired_mentions(
    candidates: list[tuple[Hit, str, str | None]], retirements: list[Retirement]
) -> dict[str, list[Retirement]]:
    """Put outdated mentions first so the primary label explains a demotion."""
    mentions = {}
    for hit, _, _ in candidates:
        named = [one for one in retirements if names_retirement(hit.text, one)]
        if named:
            named.sort(key=lambda one: not is_outdated_mention(hit, one))
            mentions[hit.record_id] = named
    return mentions
