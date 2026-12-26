"""An index holding the given records."""

from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation


def lexical_store(tmp_path, records):
    connection = open_store(tmp_path / "index.sqlite3")
    with connection:
        write_conversation(connection, "c", records)
    return connection
