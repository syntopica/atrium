"""`atrium sync`: what a pass sends to a real server on a local port."""

import json
import stat

import pytest
from planted_github_token import SECRET
from server_memory import exported, found
from sync_computer_fixture import sync_computer_fixture  # noqa: F401
from sync_environment_fixture import sync_environment_fixture  # noqa: F401
from sync_memory import Server
from sync_server_fixture import sync_server_fixture  # noqa: F401

from atrium.sync.redaction_sources import redaction_sources
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError


def test_the_first_sync_sends_records_pages_and_files(computer, server):
    computer.records(exported("conv", summary=f"token {SECRET}"))
    computer.pages(kettle="The kettle is blue.")

    report = computer.sync()

    assert (report.sent, report.pages_sent, report.refused, report.received) == (1, 1, {}, 0)
    assert len(found(server.data / "index.sqlite3", "kettle")) == 1
    assert (server.data / "forget" / "ledger.jsonl").exists()
    assert SECRET not in computer.saved().decode()
    assert stat.S_IMODE((computer.state / "connect.json").stat().st_mode) == 0o600


def test_second_sync_sends_nothing_and_opens_no_record(computer, server, monkeypatch):
    computer.records(exported("conv"), exported("other"))
    computer.pages(kettle="The kettle is blue.")
    computer.sync()
    server.requests.clear()

    def opened(_path):
        raise AssertionError("an unchanged record was opened")

    monkeypatch.setattr("atrium.sync.pending_records.read_record_file", opened)
    report = computer.sync()

    assert (report.sent, report.pages_sent, report.pages_removed) == (0, 0, 0)
    assert server.posts("/sync/records") == 0
    assert server.posts("/sync/have") == 0


def test_a_changed_record_is_sent_again_and_full_compares(computer, server):
    record = exported("conv")
    computer.records(record)
    computer.sync()
    server.requests.clear()

    assert computer.sync(full=True).sent == 0
    assert server.posts("/sync/have") == 1
    computer.records(exported("conv", summary="a second thought"))

    assert computer.sync().sent == 1


def test_the_stamp_covers_the_code_that_redacts():
    names = {path.stem for path in redaction_sources()}

    assert {
        "sent_record",
        "redact_output",
        "redact_sensitive_text",
        "redact_private_key_blocks",
        "vendor_token_patterns",
        "join_output_parts",
        "record_digest",
    } <= names


def test_a_changed_redaction_reads_every_record_again(computer, monkeypatch):
    computer.records(exported("conv"))
    computer.sync()
    read = []
    from atrium.ledger.read_record_file import read_record_file

    monkeypatch.setattr(
        "atrium.sync.pending_records.read_record_file",
        lambda path: read.append(path) or read_record_file(path),
    )
    monkeypatch.setattr("atrium.sync.run_sync_pass.redaction_fingerprint", lambda: "new")

    assert computer.sync().sent == 0
    assert len(read) == 1


@pytest.mark.parametrize("age", ["new server", "a day old"])
def test_a_recreated_server_receives_everything_again(tmp_path, computer, server, age):
    computer.records(exported("conv"), exported("other"))
    computer.pages(kettle="The kettle is blue.")
    computer.sync()
    server.stop()
    identifier = "2" * 32 if age == "new server" else "1" * 32
    again = Server(tmp_path / "again", server.port, identifier)
    try:
        computer.connect(again)
        if age == "a day old":
            path = computer.state / "sync" / "state.json"
            document = json.loads(path.read_text())
            document["compared_at"] -= 2 * 86400
            path.write_text(json.dumps(document))

        report = computer.sync()

        assert (report.sent, report.pages_sent) == (2, 1)
        assert len(found(again.data / "index.sqlite3", "durable")) == 2
    finally:
        again.stop()


def test_the_limit_caps_one_pass_and_the_rest_follows(computer):
    computer.records(exported("a"), exported("b"), exported("c"))

    assert computer.sync(limit=2).sent == 2
    assert computer.sync(limit=2).sent == 1


def test_batches_hold_two_hundred_records_at_most(computer, server):
    computer.records(*[exported(f"conv{n}") for n in range(201)])
    server.requests.clear()

    assert computer.sync().sent == 201
    assert server.posts("/sync/records") == 2


def test_a_large_record_goes_alone_and_a_huge_one_is_refused_once(computer, server):
    computer.records(
        exported("small"),
        exported("large", summary="word " * 500_000),
        exported("huge", summary="word " * 900_000),
    )
    server.requests.clear()

    report = computer.sync()

    assert (report.sent, report.refused) == (2, {"too_large": 1})
    assert server.posts("/sync/records") == 2
    assert computer.sync().refused == {}


def test_a_lost_answer_is_sent_again(computer, server, monkeypatch):
    computer.records(exported("conv"))

    def lost(connection, method, path, body=None):
        answer = server_request(connection, method, path, body)
        if path == "/sync/records":
            raise SyncError("cannot reach the server")
        return answer

    monkeypatch.setattr("atrium.sync.send_records.server_request", lost)
    with pytest.raises(SyncError):
        computer.sync()
    monkeypatch.undo()
    computer.use()

    assert computer.sync().sent == 1
