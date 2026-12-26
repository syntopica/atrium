"""Count the indexed records of a conversation."""

from load_test_sql import load_test_sql

from atrium.store.open_store import open_store


def count_conversation_records(index, conversation_id):
    connection = open_store(index, read_only=True)
    try:
        sql = load_test_sql("revisions/count_conversation_records")
        return connection.execute(sql, (conversation_id,)).fetchone()[0]
    finally:
        connection.close()
