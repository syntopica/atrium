"""Remove every derived trace of erased conversations, resumably."""

from collections.abc import Collection
from pathlib import Path
from typing import Any

from atrium.erase.clear_partials import clear_partials
from atrium.erase.delete_erased_rows import delete_erased_rows
from atrium.erase.erased_curation_candidates import erased_curation_candidates
from atrium.erase.erased_record_files import erased_record_files
from atrium.erase.erased_record_identifiers import erased_record_identifiers
from atrium.erase.erasure_journal_file import erasure_journal_file
from atrium.erase.fsync_directory_tree import fsync_directory_tree
from atrium.erase.journaled_identifiers import journaled_identifiers
from atrium.erase.remember_erased import remember_erased
from atrium.erase.scrub_curation import scrub_curation
from atrium.forget.fsync_directory import fsync_directory
from atrium.server.drop_dense_matrix import drop_dense_matrix
from atrium.sql.load_sql import load_sql
from atrium.store.open_store import open_store


def finish_erasure(
    index: Path, instance: Path, registry: Path, generation: str, conversation_ids: Collection[str]
) -> dict[str, Any]:
    """Run every step of one erasure and return what it did; the caller holds the locks.

    The intent is journaled before anything is discovered, and the journal is
    removed only when nothing is owed: no unreadable registry file and a WAL
    that truncated. Every step is safe to repeat.
    """
    curation = instance / "curation"
    journal = erasure_journal_file(instance, generation)
    remember_erased(instance, conversation_ids)
    journaled_identifiers(journal, conversation_ids, ())
    files, unreadable = erased_record_files(registry, conversation_ids)
    candidates, broken_ledgers = erased_curation_candidates(curation, conversation_ids)
    needles = journaled_identifiers(
        journal, conversation_ids, erased_record_identifiers(files) | set(candidates)
    )
    # The registry goes first: while its files exist, any ingest-synthesis
    # would put the rows back, and the journal now holds their identifiers.
    for path in files:
        path.unlink(missing_ok=True)
    drop_dense_matrix(instance)
    report: dict[str, Any] = {"record_files": len(files), "curation_candidates": len(candidates)}
    connection = open_store(index)
    try:
        with connection:
            report["index_rows_removed"] = delete_erased_rows(connection, sorted(conversation_ids))
        # The WAL still holds the pre-delete pages until a checkpoint writes
        # them back and truncates it; a reader holding an old snapshot keeps it
        # busy, which keeps the erasure pending.
        checkpoint = list(connection.execute(load_sql("store/wal_checkpoint_truncate")).fetchone())
        report["wal_checkpoint"] = checkpoint
    finally:
        connection.close()
    report["partials_removed"] = clear_partials(registry / "partials")
    report["curation"] = scrub_curation(curation, needles, broken_ledgers)
    # Again: a service may have saved the old vectors while the delete ran.
    drop_dense_matrix(instance)
    if unreadable:
        report["unreadable"] = [str(path) for path in unreadable]
    elif not checkpoint[0]:
        # The journal may only go once what it owed is on disk; rewritten files were
        # synced as they were written, their names and the removals are synced here.
        fsync_directory_tree(registry)
        fsync_directory_tree(curation)
        journal.unlink()
        fsync_directory(journal.parent)
    return report
