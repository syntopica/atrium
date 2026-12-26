"""``equal`` says nothing about what ``not_compared`` names, and the report says so."""

from dataclasses import replace

from atrium.parity.parity_report import parity_report
from atrium.record import Record
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation


def test_indexes_differing_only_in_role_and_workspace_are_equal_and_say_so(tmp_path):
    record = Record(
        record_id="r1",
        event_id="e1",
        conversation_id="c1",
        source_sha256="a" * 64,
        provider="claude-code",
        role="user",
        text="synthetic sentinel",
        authored_at=None,
        workspace="/one",
        title=None,
        event_index=0,
    )
    paths = []
    for name, row in (
        ("test", record),
        ("live", replace(record, role="assistant", workspace="/two")),
    ):
        paths.append(tmp_path / f"{name}.sqlite3")
        connection = open_store(paths[-1])
        with connection:
            write_conversation(connection, "c1", [row])
        connection.close()

    report = parity_report(*paths)

    assert report["equal"] is True
    assert report["not_compared"] == [
        "role",
        "workspace",
        "selected synthesis job",
        "review, forget and exclusion decisions",
        "vector membership and values",
    ]
