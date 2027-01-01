"""Measure explicit two-edge reads against literal document paths."""

import sqlite3
from statistics import median
from time import perf_counter

from atrium.record import Record
from atrium.reviewed.follow_path import follow_path


def path_replay(
    db: sqlite3.Connection, chunks: list[Record], targets: dict[str, set[str]]
) -> dict[str, int | float]:
    """Supply the correct intermediate chunk and destination, counting all missed lookups."""
    expected = found = direct = 0
    times = []
    for root in chunks:
        first = targets[root.record_id]
        if not first:
            continue
        origin = (root.record_id, root.source_sha256)
        positions = {}
        for page in range(1, 11):
            menu = follow_path(db, origin, [], None, page)
            positions.update({link["record_id"]: str(page) for link in menu["links"]})
            if "next_page" not in menu:
                break
        for middle in chunks:
            if middle.conversation_id not in first:
                continue
            destinations = targets[middle.record_id] - {root.conversation_id}
            expected += len(destinations)
            direct += len(destinations & first)
            if not destinations or middle.record_id not in positions:
                continue
            via = [[middle.record_id, middle.source_sha256, positions[middle.record_id]]]
            remaining = set(destinations)
            for page in range(1, 11):
                menu = follow_path(db, origin, via, None, page)
                for item in menu["links"]:
                    if item["path"] not in remaining:
                        continue
                    start = perf_counter()
                    response = follow_path(
                        db, origin, via, [item["record_id"], item["revision"]], page
                    )
                    times.append((perf_counter() - start) * 1000)
                    hit = response["evidence"][0]
                    if (
                        hit["note_path"] == item["path"]
                        and hit["source_sha256"] == item["revision"]
                    ):
                        found += 1
                        remaining.remove(item["path"])
                if not remaining or "next_page" not in menu:
                    break
    return {
        "two_edge_expected": expected,
        "two_edge_read": found,
        "also_direct": direct,
        "two_edge_median_ms": round(median(times), 3) if times else 0,
    }
