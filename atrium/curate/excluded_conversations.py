"""Use the raw ingest's automation verdicts for curation."""

from contextlib import closing
from pathlib import Path

from atrium.store.open_store import open_store
from atrium.store.read_source_revisions import read_source_revisions


def excluded_conversations(index: Path) -> set[str]:
    """Return automation IDs without creating an index for an unindexed registry."""
    if not index.exists():
        return set()
    with closing(open_store(index, read_only=True)) as connection:
        return {
            conversation_id
            for conversation_id, revision in read_source_revisions(connection).items()
            if revision.disposition == "excluded_automation"
        }
