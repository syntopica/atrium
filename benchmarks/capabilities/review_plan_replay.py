"""Rotate the declared support relationship while holding real links constant."""

import sqlite3
from typing import Any

from atrium.record import Record
from atrium.temporal.support_report import support_report


def review_plan_replay(
    db: sqlite3.Connection, chunks: list[Record], targets: dict[str, set[str]]
) -> dict[str, int]:
    """Test three synthetic evidence graphs for each labeled repository edge."""
    notes = {row.conversation_id: row for row in chunks}
    at = "2026-12-31T00:00:00Z"
    expected = matched = false_losses = 0
    for source in chunks:
        for path in sorted(targets[source.record_id]):
            backup = next(
                row for name, row in notes.items() if name not in {path, source.conversation_id}
            )
            entries: dict[str, Any] = {}
            for name, row in (("original", notes[path]), ("claim", source), ("backup", backup)):
                entries[name] = {
                    "passage": {
                        "record_id": row.record_id,
                        "revision": row.source_sha256,
                        "start": 0,
                        "end": len(row.text),
                    },
                    "observed": at,
                    "effective": at,
                    "expires": None,
                    "withdrawn": None,
                    "reviewed": True,
                    "alternatives": [],
                }
            data = {
                "entries": entries,
                "known_at": at,
                "effective_at": at,
                "corrections": [],
                "proposal": {
                    "target": "original",
                    "effective": at,
                    "recorded": at,
                    "withdrawn": None,
                },
            }
            for category, groups in (
                ("lost_support", [["original"]]),
                ("still_supported", [["original"], ["backup"]]),
                ("linked_chunks_only", []),
            ):
                entries["claim"]["alternatives"] = groups
                report = support_report(db, "fixture", data, review_plan=True)
                plan = report["review_plan"]
                expected += 1
                matched += [group for group, labels in plan.items() if "claim" in labels] == [
                    category
                ]
                false_losses += category != "lost_support" and "claim" in plan["lost_support"]
    return {
        "review_cases": expected,
        "review_matched": matched,
        "review_false_losses": false_losses,
    }
