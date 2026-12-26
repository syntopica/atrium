"""The indexed role of each record."""

from server_memory import rows


def roles_by_record(index):
    return {row[4]: row[0] for row in rows(index)}
