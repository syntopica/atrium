"""Run a stored statement against an index."""

from load_test_sql import load_test_sql

from atrium.store.open_store import open_store


def query_index(index, sql, *parameters):
    connection = open_store(index, read_only=True)
    try:
        return connection.execute(load_test_sql(sql), parameters).fetchall()
    finally:
        connection.close()
