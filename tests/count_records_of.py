"""Count a conversation's records through `query_index`."""

from query_index import query_index as _query


def count_records_of(index, conversation_id):
    return _query(index, "revisions/count_conversation_records", conversation_id)[0][0]
