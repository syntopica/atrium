"""Note what is about to be stored, so a crash cannot leave it out of the index."""

import json
from collections.abc import Iterable
from pathlib import Path

from atrium.server.publish_bytes_atomically import publish_bytes_atomically


def mark_pending(data: Path, records: Iterable[str] = (), pages: Iterable[str] = ()) -> None:
    """Add job keys and page paths to ``unindexed.json``; call under the index lock."""
    journal = data / "unindexed.json"
    old = json.loads(journal.read_bytes()) if journal.exists() else {"records": [], "pages": []}
    pending = {
        "records": sorted({*old["records"], *records}),
        "pages": sorted({*old["pages"], *pages}),
    }
    publish_bytes_atomically(data, journal, json.dumps(pending).encode())
