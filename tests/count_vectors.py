"""Count the stored vectors."""

from load_test_sql import load_test_sql

from atrium.store.open_store import open_store


def count_vectors(index):
    connection = open_store(index, read_only=True)
    try:
        return connection.execute(load_test_sql("count_vectors")).fetchone()[0]
    finally:
        connection.close()
