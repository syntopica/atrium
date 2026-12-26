"""Give every record of a conversation a blank vector."""

from load_test_sql import load_test_sql

from atrium.store.open_store import open_store


def embed_conversation(index, conversation_id):
    connection = open_store(index)
    with connection:
        for (record_id,) in connection.execute(
            load_test_sql("revisions/select_record_ids"), (conversation_id,)
        ).fetchall():
            connection.execute(load_test_sql("insert_vector"), (record_id, b"\0" * 8))
    connection.close()
