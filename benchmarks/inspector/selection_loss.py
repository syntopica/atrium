"""Distinguish a missing slot from missing text within a selected slot."""

from typing import Any

from atrium.retrieve.hit import Hit
from benchmarks.inspector.passage import Passage
from benchmarks.inspector.selected_ids import selected_ids


def selection_loss(
    passage: Passage, rows: list[tuple[Hit, str, str | None]], response: dict[str, Any]
) -> str:
    """Check the exact excerpt before testing counterfactual selections."""
    key = passage.record_id
    for item in response["evidence"]:
        if item["record_id"] == key:
            if item["source_sha256"] != passage.revision:
                return "unknown"
            if item["excerpt_start"] <= passage.start and passage.end <= item["excerpt_end"]:
                return "included"
            return "excerpt_clipped"
    roots = [row for row in rows if row[1] != "link"]
    if key in selected_ids(roots, response):
        return "link_displacement"
    if key not in selected_ids(rows, response, unlimited=True):
        return "deduplicated"
    return "rank_cut"
