"""Collect the job keys and hosted order for a rebuild from files."""

from pathlib import Path

from atrium.server.read_server_record import read_server_record
from atrium.server.registry_paths import registry_paths


def scan_rebuild_records(data: Path) -> tuple[dict[str, set[str]], list[str], list[Path]]:
    """Return the conversations, hosted keys in date order and paths to quarantine."""
    conversations: dict[str, set[str]] = {}
    hosted: list[tuple[str, str]] = []
    damaged: list[Path] = []
    for path in registry_paths(data):
        record = read_server_record(path)
        if record is None:
            damaged.append(path)
            continue
        conversations.setdefault(record["conversation_id"], set()).add(path.stem)
        if "writer" in record:
            hosted.append((record.get("authored_at") or "", path.stem))
    return conversations, [key for _, key in sorted(hosted)], damaged
