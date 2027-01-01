"""Compare incoming menus to independently labeled repository links."""

import sqlite3
from statistics import median
from time import perf_counter

from atrium.record import Record
from atrium.reviewed.backlinks import backlinks


def backlink_replay(
    db: sqlite3.Connection, chunks: list[Record], targets: dict[str, set[str]]
) -> dict[str, int | float]:
    """Include destinations without inbound references and recheck each listed source."""
    notes = {row.conversation_id: (row.record_id, row.source_sha256) for row in chunks}
    expected = {(key, path) for key, paths in targets.items() for path in paths}
    found = set()
    times = []
    for path, destination in notes.items():
        start = perf_counter()
        pages = [backlinks(db, destination, "docs", 1)]
        while "next_page" in pages[-1]:
            pages.append(backlinks(db, destination, "docs", pages[-1]["next_page"]))
        times.append((perf_counter() - start) * 1000)
        for page, menu in enumerate(pages, 1):
            for entry in menu["backlinks"]:
                source = [entry["record_id"], entry["revision"]]
                result = backlinks(db, destination, "docs", page, source)
                hit = result["evidence"][0]
                if [hit["record_id"], hit["source_sha256"]] == source:
                    found.add((hit["record_id"], path))
    return {
        "backlinks_expected": len(expected),
        "backlinks_verified": len(found & expected),
        "backlinks_unlabeled": len(found - expected),
        "backlinks_median_ms": round(median(times), 3),
    }
