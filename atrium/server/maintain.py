"""Bring the index up to what the server folder holds."""

import threading
from pathlib import Path

from atrium.erase.erased_conversations_file import erased_conversations_file
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.server.apply_when_changed import apply_when_changed
from atrium.server.embed_received import embed_received
from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.index_pending import index_pending
from atrium.server.rebuild_index import rebuild_index
from atrium.server.remove_unwanted import remove_unwanted
from atrium.store.open_store import open_store


def maintain(data: Path, engine_lock: threading.Lock, words_only: bool) -> None:
    """Finish interrupted imports, apply deletions and recipes, then embed."""
    if (data / "unindexed.json").exists():
        with hold_data_lock(data):
            connection = open_store(data / "index.sqlite3")
            try:
                index_pending(data, connection)
            finally:
                connection.close()
    ledger = forget_ledger_file({"ATRIUM_STATE": str(data)})
    apply_when_changed(data, "removals", [ledger, erased_conversations_file(data)], remove_unwanted)
    recipes = data / "synthesis" / "active-recipe.json"
    apply_when_changed(data, "recipes", [recipes], rebuild_index)
    if not words_only:
        embed_received(data, engine_lock)
