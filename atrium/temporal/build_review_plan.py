"""Prioritize reviewed descendants without treating references as dependency edges."""

import sqlite3

from atrium.temporal.linked_inventory_labels import linked_inventory_labels
from atrium.temporal.passage import Passage


def build_review_plan(
    db: sqlite3.Connection,
    keys: dict[str, Passage],
    target: Passage,
    states: dict[Passage, str],
    changes: dict[Passage, tuple[str, str]],
) -> dict[str, list[str]]:
    """Partition impact by prior grounding and the proposed support state."""
    plan: dict[str, list[str]] = {
        "lost_support": [],
        "needs_evidence": [],
        "still_supported": [],
        "previously_unresolved": [],
    }
    categories = {
        "unsupported": "lost_support",
        "unknown": "needs_evidence",
        "supported": "still_supported",
    }
    candidates = {}
    for label, key in sorted(keys.items()):
        if key in changes:
            before, after = changes[key]
            group = categories[after] if before == "supported" else "previously_unresolved"
            plan[group].append(label)
        elif key != target and states.get(key) == "supported":
            candidates[label] = key
    return {**plan, **linked_inventory_labels(db, target, candidates)}
