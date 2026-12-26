"""Keep an erasure's identifiers on disk until every store is scrubbed."""

import json
import os
from collections.abc import Collection
from pathlib import Path

from atrium.erase.read_journal import read_journal
from atrium.forget.fsync_directory import fsync_directory


def journaled_identifiers(
    journal: Path, conversation_ids: Collection[str], found: Collection[str]
) -> set[str]:
    """Return every identifier of this erasure, after writing them durably.

    Each store the erasure cleans is also where some of its identifiers came
    from: the registry files give the job keys, the candidate ledger gives the
    candidate ids. A run that failed after cleaning one of them could not find
    those ids again, so they are written here before anything is deleted and
    the caller removes the journal only once the run completed.
    """
    known_conversations, known = read_journal(journal)
    known_conversations.update(conversation_ids)
    known.update(known_conversations, found)
    temporary = journal.with_name(f".{journal.name}.tmp-{os.getpid()}")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(
            {"conversation_ids": sorted(known_conversations), "identifiers": sorted(known)}, handle
        )
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(journal)
    fsync_directory(journal.parent)
    return known
