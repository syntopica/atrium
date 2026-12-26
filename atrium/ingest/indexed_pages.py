"""The identifiers a page sweep would reconcile."""

from pathlib import Path

from atrium.sql.load_sql import load_sql
from atrium.store.open_store import open_store


def indexed_pages(index: Path) -> dict[str, set[str]]:
    """Read the current note inventory without creating a missing store."""
    inventory: dict[str, set[str]] = {}
    if not index.exists():
        return inventory
    connection = open_store(index, read_only=True)
    try:
        for provider, _role, name, _digest in connection.execute(load_sql("sync/served_notes")):
            inventory.setdefault(provider, set()).add(name)
    finally:
        connection.close()
    return inventory
