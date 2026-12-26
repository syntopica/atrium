"""Reconcile a complete archive after validating its manifest."""

import sqlite3
from typing import Any

from atrium.ingest.generation_sweep_providers import generation_sweep_providers
from atrium.store.delete_absent_conversations import delete_absent_conversations
from atrium.store.delete_absent_revisions import delete_absent_revisions
from atrium.store.mark_revision_backfill import mark_revision_backfill
from atrium.store.write_archive_generation import write_archive_generation


def sweep_archive(
    connection: sqlite3.Connection, manifest: dict[str, Any], seen_by_provider: dict[str, set[str]]
) -> int:
    """Remove absent revisions and publish the generation in the caller's transaction."""
    removed = 0
    for provider in generation_sweep_providers(connection, manifest):
        seen_by_provider.setdefault(provider, set())
    for provider, seen in seen_by_provider.items():
        removed += delete_absent_conversations(connection, provider, seen)
        delete_absent_revisions(connection, provider, seen)
    mark_revision_backfill(connection)
    # Only a full ingest speaks for a generation: a slice covers a subset.
    write_archive_generation(connection, manifest.get("generationId"))
    return removed
