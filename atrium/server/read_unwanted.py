"""What the source told the server to keep out."""

from pathlib import Path

from atrium.erase.erased_conversations_file import erased_conversations_file
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forgotten_ids import forgotten_ids


def read_unwanted(data: Path) -> tuple[frozenset[str], frozenset[str]]:
    """Return the forgotten record ids and the excluded conversation ids."""
    forgotten = forgotten_ids(forget_ledger_file({"ATRIUM_STATE": str(data)}))
    listed = erased_conversations_file(data)
    excluded = listed.read_text(encoding="utf-8").split("\n") if listed.exists() else []
    return forgotten, frozenset(filter(None, excluded))
