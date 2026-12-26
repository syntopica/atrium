"""The index identity of a registry record."""

from atrium.ingest.record_identity import record_identity


def synthesis_record_id(record):
    return record_identity(f"synthesis/{record['conversation_id']}", record["episode_id"])
