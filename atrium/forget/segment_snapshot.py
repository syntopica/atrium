"""Require a fully delivered segment inventory for the selected index."""

import json
from pathlib import Path

from atrium.doctor.resolve_segment_inventory import resolve_segment_inventory
from atrium.store.index_generation import index_generation


def segment_snapshot(archive: Path, state: Path, index: Path) -> tuple[str, int]:
    """Bind the inventory to both the active generation and the indexed one."""
    inventory = resolve_segment_inventory(archive, state, state / "segment-inventory.json")
    if not isinstance(inventory, dict) or inventory["pendingDeliveries"]:
        raise ValueError("refresh the segment inventory")
    count = inventory.get("conversations")
    reference = archive.parent / "segments" / "current-generation.json"
    current = json.loads(reference.read_text(encoding="utf-8"))["generationId"]
    if current != inventory["generationId"] or current != index_generation(index):
        raise ValueError("refresh the index after a generation change")
    if type(count) is not int or count < 0:
        raise ValueError("missing conversation count")
    return current, count
