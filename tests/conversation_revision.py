"""Read the stored revision of a conversation."""

from load_test_sql import load_test_sql

from atrium.store.open_store import open_store


def conversation_revision(index, conversation_id):
    connection = open_store(index, read_only=True)
    try:
        sql = load_test_sql("revisions/select_revision")
        return connection.execute(sql, (conversation_id,)).fetchone()
    finally:
        connection.close()
