"""Locate unwanted files without blocking removal of their indexed rows."""

from pathlib import Path

from atrium.ingest.record_identity import record_identity
from atrium.server.read_server_record import read_server_record
from atrium.server.registry_paths import registry_paths


def unwanted_files(
    data: Path, forgotten: frozenset[str], excluded: frozenset[str]
) -> tuple[dict[str, list[Path]], bool]:
    """Return readable matches and whether part of the scan needs another attempt."""
    doomed: dict[str, list[Path]] = {}
    incomplete = False
    try:
        for path in registry_paths(data):
            try:
                record = read_server_record(path)
            except OSError:
                record = None
            if record is None:
                incomplete = True
                continue
            conversation_id = record["conversation_id"]
            record_id = record_identity(f"synthesis/{conversation_id}", record["episode_id"])
            if record_id in forgotten or conversation_id in excluded:
                doomed.setdefault(conversation_id, []).append(path)
    except OSError:
        incomplete = True
    return doomed, incomplete
