"""Check current note links only for visible, supported inventory entries."""

import sqlite3

from atrium.context.note_path import note_path
from atrium.reviewed.links_to_note import links_to_note
from atrium.reviewed.pinned_record import pinned_record
from atrium.temporal.passage import Passage


def linked_inventory_labels(
    db: sqlite3.Connection, target: Passage, candidates: dict[str, Passage]
) -> dict[str, list[str]]:
    """Return labels only. The link applies to a whole note, never to an exact span."""
    destination, _ = pinned_record(db, target.record_id, target.revision)
    warnings: set[str] = set()
    labels = []
    if destination.role != "note":
        return {"linked_chunks_only": [], "warnings": []}
    for label, key in candidates.items():
        hit, _ = pinned_record(db, key.record_id, key.revision)
        if (
            hit.role != "note"
            or hit.provider != destination.provider
            or hit.conversation_id == destination.conversation_id
        ):
            continue
        if note_path(hit.conversation_id) != hit.conversation_id:
            warnings.add("invalid_note_path")
            continue
        if links_to_note(db, destination, hit.conversation_id, hit.text, warnings):
            labels.append(label)
    return {"linked_chunks_only": labels, "warnings": sorted(warnings)}
