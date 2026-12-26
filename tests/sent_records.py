"""The records an index would send."""

from atrium.store.open_store import open_store
from atrium.sync.served_records import served_records


def sent_records(index, state, held_back=frozenset()):
    connection = open_store(index)
    try:
        return list(served_records(connection, state / "synthesis", held_back))
    finally:
        connection.close()
