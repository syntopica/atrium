"""Every key that is or was the source key."""

from pathlib import Path

from atrium.server.read_key_events import read_key_events


def source_key_ids(data: Path) -> frozenset[str]:
    """Return their ids; a revoked source key still counts for what it sent."""
    events = read_key_events(data)
    return frozenset(e["key_id"] for e in events if e["event"] == "add" and e["source"])
