"""Which record of each episode the index serves, by active-recipe priority."""

from collections.abc import Iterable
from typing import Any


def choose_served_records(
    records: Iterable[dict[str, Any]], priority: list[str]
) -> dict[str, dict[str, Any]]:
    """Return one record per episode, the highest-priority model winning.

    Between two jobs of one model the later synthesis wins: the earlier one was
    made from a source that has since changed. Without that stamp the first
    read stays.

    A model absent from the priority list ranks last rather than being
    dropped: an episode only that population covers is still served, because
    dropping it is how 3,686 already-paid-for episodes silently vanished from
    the index on 2026-08-30.
    """
    rank = {model: position for position, model in enumerate(priority)}
    chosen: dict[str, dict[str, Any]] = {}
    for record in records:
        key = record["episode_id"]
        record_rank = rank.get(record.get("model_requested", ""), len(priority))
        best = chosen.get(key)
        if best is not None:
            best_rank = rank.get(best.get("model_requested", ""), len(priority))
            later = (record.get("synthesized_at") or "") > (best.get("synthesized_at") or "")
            if record_rank > best_rank or (record_rank == best_rank and not later):
                continue
        chosen[key] = record
    return chosen
