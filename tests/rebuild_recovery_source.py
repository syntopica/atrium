"""Rebuild the source index using the normal ingestion order."""

from authority_corpus import ingest

from atrium.commands.run_ingest_notes import run_ingest_notes
from atrium.commands.run_ingest_synthesis import run_ingest_synthesis


def rebuild_recovery_source(root):
    index = root / "state/index.sqlite3"
    assert not index.exists()
    assert ingest(index, root / "archive.jsonl") == 0
    assert run_ingest_synthesis(index) == 0
    assert run_ingest_notes(index, root / "notes", "brain", ()) == 0
    return index
