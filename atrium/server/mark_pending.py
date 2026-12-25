"""Note what is about to be stored, so a crash cannot leave it out of the index."""

import json
from collections.abc import Iterable
from pathlib import Path

from atrium.server.publish_bytes_atomically import publish_bytes_atomically


def mark_pending(
    data: Path,
    records: Iterable[str] = (),
    pages: Iterable[str] = (),
    conversations: Iterable[str] = (),
) -> None:
    """Add to ``unindexed.json``; call under the index lock.

    ``conversations`` names those about to lose a record, which no job key
    leads to afterwards.
    """
    journal = data / "unindexed.json"
    added = {"records": records, "pages": pages, "conversations": conversations}
    old = json.loads(journal.read_bytes()) if journal.exists() else {}
    pending = {kind: sorted({*old.get(kind, ()), *names}) for kind, names in added.items()}
    publish_bytes_atomically(data, journal, json.dumps(pending).encode())
