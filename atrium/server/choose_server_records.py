"""Which record of each episode the server serves."""

from collections.abc import Iterable, Mapping
from functools import partial
from pathlib import Path
from typing import Any

from atrium.review.choose_reviewed_records import choose_reviewed_records
from atrium.server.source_key_ids import source_key_ids
from atrium.synthesize.choose_served_records import choose_served_records
from atrium.synthesize.read_recipe_priority import read_recipe_priority


def choose_server_records(
    data: Path, records: Iterable[dict[str, Any]], reviews: Mapping[str, str]
) -> dict[str, dict[str, Any]]:
    """Choose as a computer does, among those of a source key when there is one."""
    priority = read_recipe_priority(data / "synthesis")
    sources = source_key_ids(data)
    choose = partial(choose_served_records, priority=priority)

    def among(group: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        held = list(group)
        return choose(held) | choose([r for r in held if r.get("received_from") in sources])

    return choose_reviewed_records(records, reviews, among)
