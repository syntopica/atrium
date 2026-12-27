"""Which of the named records the synthesis registry holds."""

from pathlib import Path

from atrium.ingest.record_identity import record_identity
from atrium.synthesize.read_records import read_records


def registry_record_ids(registry: Path, targets: list[str]) -> set[str]:
    """Return the ``targets`` some registry record has as its index record id.

    A record id is a digest of the episode, not the name of its file, so this
    reads every record: it is for a computer without an index.
    """
    ids = (
        record_identity(f"synthesis/{record['conversation_id']}", record["episode_id"])
        for record in read_records(registry)
    )
    return set(targets).intersection(ids)
