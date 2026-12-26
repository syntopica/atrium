"""What an erasure journal names."""

import json
from pathlib import Path


def read_journal(journal: Path) -> tuple[set[str], set[str]]:
    """Return the journal's conversation ids and every identifier, or two empty sets.

    An older journal is a bare list that does not say which entries are
    conversations, so all of them count as both.
    """
    if not journal.is_file():
        return set(), set()
    stored = json.loads(journal.read_text(encoding="utf-8"))
    if isinstance(stored, list):
        return set(stored), set(stored)
    return set(stored["conversation_ids"]), set(stored["identifiers"])
