"""Fresh and concurrent syncs must respect the source computer's decisions."""

import json

import pytest
from hosted_memory import remembered, seeded, session_key
from server_memory import exported, found
from sync_memory import Computer, Server

from atrium.cli import main
from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.ingest.record_identity import record_identity
from atrium.review.review_ledger_file import review_ledger_file
from atrium.server.add_key import add_key
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError


@pytest.fixture
def pair(tmp_path, monkeypatch):
    monkeypatch.delenv("ATRIUM_SERVER_KEY", raising=False)
    computer = Computer(tmp_path / "source", monkeypatch)
    server = Server(tmp_path / "data")
    try:
        yield computer, server
    finally:
        server.stop()


def test_secondary_waits_for_both_deletion_files(pair, tmp_path, monkeypatch):
    computer, server = pair
    other = Computer(tmp_path / "other", monkeypatch)
    other.records(exported("offline"))
    other.connect(server, add_key(server.data, "other", frozenset({"sync"})))
    with pytest.raises(SyncError, match="source computer must sync first"):
        other.sync()
    assert not any(entry[2] for entry in json.loads(other.saved())["records"].values())
    assert not found(server.data / "index.sqlite3", "offline")
    server.requests.clear()
    seeded(computer, server)
    first = server.requests.index(("POST", "/sync/records"))
    assert ("PUT", "/sync/files/forget") in server.requests[:first]
    assert ("PUT", "/sync/files/excluded") in server.requests[:first]
    assert other.sync().sent == 1


@pytest.mark.parametrize("decision", ["withdraw", "forget"])
def test_a_decision_during_a_request_wins(pair, monkeypatch, decision):
    computer, server = pair
    seeded(computer, server)
    receipt = remembered(server, session_key(server))
    rid = receipt["record_id"]
    computer.sync()
    append_ledger(review_ledger_file(), [{"record_id": rid, "event": "accept"}])
    assert main(["review", "--withdraw", rid]) == 0
    append_ledger(review_ledger_file(), [{"record_id": rid, "event": "accept"}])

    def request(*args, **kwargs):
        answer = server_request(*args, **kwargs)
        if args[2] == "/sync/hosted?after=0":
            if decision == "withdraw":
                assert main(["review", "--withdraw", rid]) == 0
            else:
                append_ledger(forget_ledger_file(), [{"record_id": rid, "event": "forget"}])
        return answer

    monkeypatch.setattr("atrium.sync.receive_hosted.server_request", request)
    computer.sync(full=True)
    assert not found(computer.index, "kettle")


def test_sync_access_log_identifies_stored_and_returned_records(pair):
    computer, server = pair
    seeded(computer, server)
    receipt = remembered(server, session_key(server))
    computer.sync()
    entries = [
        json.loads(line)
        for path in server.data.glob("access-*.jsonl")
        for line in path.read_text().splitlines()
    ]

    def ids(path):
        return [rid for item in entries if item["operation"] == path for rid in item["record_ids"]]

    assert record_identity("synthesis/seed", "seed-ep-1") in ids("/sync/records")
    assert receipt["record_id"] in ids("/sync/hosted")
