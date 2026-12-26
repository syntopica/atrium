"""A minimal record holding the text a lexical query reads."""

from atrium.record import Record


def lexical_record(record_id, text):
    return Record(
        record_id=record_id,
        event_id=record_id,
        conversation_id="c",
        source_sha256="s",
        provider="test",
        role="user",
        text=text,
        authored_at="2026-08-25T00:00:00Z",
        workspace=None,
        title=None,
        event_index=0,
    )
