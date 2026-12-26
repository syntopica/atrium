"""`atrium sync`: what a pass sends to a real server on a local port."""

import hashlib
import json
import stat
import time

import pytest
from server_memory import exported, found
from sync_memory import Computer, Server

from atrium.cli import main
from atrium.erase.writer_commands import WRITER_COMMANDS
from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.ingest.record_identity import record_identity
from atrium.server.add_key import add_key
from atrium.sync.redaction_sources import redaction_sources
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError
from atrium.sync.sync_lock import sync_lock

SECRET = "ghp_" + "A1b2C3d4E5" * 3


@pytest.fixture(autouse=True)
def _environment(monkeypatch):
    monkeypatch.delenv("ATRIUM_SERVER_KEY", raising=False)
    monkeypatch.delenv("SYNTOPICA_DATA", raising=False)


@pytest.fixture
def server(tmp_path):
    running = Server(tmp_path / "data")
    yield running
    running.stop()


@pytest.fixture
def computer(tmp_path, monkeypatch, server):
    one = Computer(tmp_path / "one", monkeypatch)
    one.connect(server)
    return one


def _wait(condition):
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline, "the server did not get there"
        time.sleep(0.01)


def _forget(computer, conversation, event="forget"):
    computer.use()
    record_id = record_identity(f"synthesis/{conversation}", f"{conversation}-ep-1")
    append_ledger(forget_ledger_file(), [{"record_id": record_id, "event": event}])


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


def test_an_offline_computer_does_not_bring_back_a_forgotten_record(
    tmp_path, computer, server, monkeypatch
):
    computer.records(exported("conv"))
    computer.sync()
    offline = Computer(tmp_path / "two", monkeypatch)
    offline.records(exported("conv"))
    offline.connect(server, add_key(server.data, "two", frozenset({"sync"})))
    _forget(computer, "conv")
    computer.sync()
    _wait(lambda: not found(server.data / "index.sqlite3", "conv"))

    report = offline.sync()

    assert report.refused == {"forgotten": 1}
    assert not found(server.data / "index.sqlite3", "conv")
    server.requests.clear()
    assert offline.sync().refused == {}
    assert server.posts("/sync/records") == 0


def test_a_restored_record_is_sent_again(computer, server):
    computer.records(exported("conv"))
    computer.sync()
    _forget(computer, "conv")
    computer.sync()
    _wait(lambda: not found(server.data / "index.sqlite3", "conv"))
    _forget(computer, "conv", "restore")

    assert computer.sync().sent == 1
    _wait(lambda: found(server.data / "index.sqlite3", "conv"))


@pytest.mark.usefixtures("unverified_writers")
def test_a_computer_that_is_not_the_source_sends_no_pages_or_files(tmp_path, server, monkeypatch):
    one = Computer(tmp_path / "one", monkeypatch)
    one.records()
    one.connect(server)
    one.sync()
    two = Computer(tmp_path / "two", monkeypatch)
    hosted = exported("hosted")
    hosted.record["writer"] = "laptop"
    two.records(exported("conv"), hosted)
    two.pages(kettle="The kettle is blue.")
    two.connect(server, add_key(server.data, "two", frozenset({"sync"})))
    server.requests.clear()

    report = two.sync()

    assert (report.sent, report.pages_sent) == (1, 0)
    assert [path for _method, path in server.requests if "pages" in path or "files" in path] == []
    assert not found(server.data / "index.sqlite3", "hosted")
    two.connect(server)
    assert two.sync().sent == 1


def test_two_syncs_at_once_run_one(computer, server, capsys):
    computer.records(exported("conv"))
    server.requests.clear()

    with sync_lock(computer.state):
        assert main(["sync"]) == 0

    assert "already running" in capsys.readouterr().err
    assert server.requests == []


def test_sync_writes_and_takes_the_erase_gate():
    assert "sync" in WRITER_COMMANDS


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


def test_an_episode_held_back_by_redaction_is_counted(computer, monkeypatch, capsys):
    computer.records(exported("conv"))
    monkeypatch.setattr("atrium.sync.sent_record.redact_output", lambda _output: None)

    assert computer.sync().held_back == 1
    assert computer.sync().held_back == 1
    assert main(["sync"]) == 0
    assert "held back by redaction: 1" in capsys.readouterr().out


def test_held_back_ids_are_not_sent(computer):
    record, page = exported("conv"), "brain/kettle.md"
    computer.records(record)
    computer.pages(kettle="The kettle is blue.")
    (computer.state / "sync").mkdir(exist_ok=True)
    (computer.state / "sync" / "held-back.txt").write_text(f"{record.job_key}\n{page}\n")

    report = computer.sync()

    assert (report.sent, report.pages_sent) == (0, 0)


def test_removing_many_pages_stops_before_any_record(computer, server, capsys):
    computer.pages(one="first page", two="second page")
    computer.sync()
    for name in ("one", "two"):
        (computer.notes / f"{name}.md").unlink()
    computer.pages()
    computer.records(exported("conv"))
    server.requests.clear()

    assert main(["sync"]) == 1

    message = capsys.readouterr().err
    assert "2 pages" in message
    assert "--confirm-removal" in message
    assert server.posts("/sync/records") == 0
    assert computer.sync(confirm_removal=True).pages_removed == 2


def test_a_shorter_ledger_stops_the_pass(computer, server):
    computer.records()
    _forget(computer, "gone")
    computer.sync()
    forget_ledger_file().write_bytes(b"")
    computer.records(exported("conv"))
    server.requests.clear()

    with pytest.raises(SyncError, match="forget ledger"):
        computer.sync()

    assert server.posts("/sync/records") == 0


def test_a_page_edited_since_the_ingest_stays_on_the_server(computer, server):
    computer.pages(kettle="The kettle is blue.")
    computer.sync()
    (computer.notes / "kettle.md").write_text("The kettle is red.")

    report = computer.sync()

    assert (report.pages_sent, report.pages_removed) == (0, 0)
    assert len(found(server.data / "index.sqlite3", "kettle")) == 1


def test_export_writes_exactly_what_would_be_sent_and_contacts_nobody(
    computer, server, tmp_path, capsys
):
    record = exported("conv", summary=f"token {SECRET}")
    computer.records(record)
    computer.pages(kettle="The kettle is blue.")
    computer.sync()
    before = computer.saved()
    server.requests.clear()
    target = tmp_path / "export"

    assert main(["sync", "--export", str(target)]) == 0

    assert server.requests == []
    assert computer.saved() == before
    files = {str(p.relative_to(target)): p for p in target.rglob("*") if p.is_file()}
    assert set(files) == {
        f"records/{record.job_key}.json",
        "pages/brain/note/kettle.md",
        "files/forget",
        "files/review",
        "files/excluded",
        "files/recipes",
    }
    document = json.loads(files[f"records/{record.job_key}.json"].read_text())
    assert document["job_key"] == record.job_key
    assert SECRET not in document["record"]["output"]["summary"]
    assert {stat.S_IMODE(p.stat().st_mode) for p in files.values()} == {0o600}
    assert {stat.S_IMODE(p.stat().st_mode) for p in [target, *target.rglob("*")] if p.is_dir()} == {
        0o700
    }
    text = "The kettle is blue."
    assert hashlib.sha256(files["pages/brain/note/kettle.md"].read_bytes()).hexdigest() == (
        hashlib.sha256(text.encode()).hexdigest()
    )
    assert server.key not in "".join(p.read_text() for p in files.values())

    assert main(["sync", "--export", str(target)]) == 1
    assert "empty" in capsys.readouterr().err


def test_a_file_error_is_reported_without_its_path(computer, monkeypatch, capsys):
    def denied(*_args, **_options):
        raise PermissionError(13, "Permission denied", "/notes/a-private-title.md")

    monkeypatch.setattr("atrium.commands.run_sync.run_sync_pass", denied)

    assert main(["sync"]) == 1
    assert capsys.readouterr().err == "sync: Permission denied\n"


@pytest.mark.parametrize("name", ["forget", "review", "excluded", "recipes"])
def test_a_decision_file_over_the_limit_stops_the_pass(computer, server, monkeypatch, name):
    computer.records(exported("conv"))
    computer.pages(kettle="The kettle is blue.")
    content = b"x" * (32 * 1024 * 1024 + 1)
    monkeypatch.setattr("atrium.sync.run_sync_pass.source_files", lambda *_args: {name: content})
    server.requests.clear()

    with pytest.raises(SyncError, match=rf"{name}.*32 MiB"):
        computer.sync()

    assert (server.posts("/sync/records"), server.posts("/sync/pages/list")) == (0, 0)
