"""What the source told the server to keep out."""

from collections.abc import Mapping
from pathlib import Path

from atrium.erase.erased_conversations_file import erased_conversations_file
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forgotten_ids import forgotten_ids
from atrium.server.read_applied_reviews import read_applied_reviews


def read_unwanted(data: Path) -> tuple[frozenset[str], frozenset[str], Mapping[str, str]]:
    """Return the forgotten record ids, the excluded conversations and the applied review decisions."""
    environ = {"ATRIUM_STATE": str(data)}
    forgotten = forgotten_ids(forget_ledger_file(environ))
    listed = erased_conversations_file(data)
    excluded = listed.read_text(encoding="utf-8").split("\n") if listed.exists() else []
    # Not the ledger: only apply_reviews moves the index to a newer decision.
    reviews = read_applied_reviews(data) or {}
    return forgotten, frozenset(filter(None, excluded)), reviews
