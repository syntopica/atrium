"""`atrium sync`: what a pass refuses, holds back or never sends."""

import hashlib
import json
import stat

import pytest
from planted_github_token import SECRET
from server_memory import exported, found
from sync_computer_fixture import sync_computer_fixture  # noqa: F401
from sync_environment_fixture import sync_environment_fixture  # noqa: F401
from sync_memory import Computer
from sync_server_fixture import sync_server_fixture  # noqa: F401
from wait_until import wait_until as _wait

from atrium.cli import main
from atrium.erase.writer_commands import WRITER_COMMANDS
from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.ingest.record_identity import record_identity
from atrium.server.add_key import add_key
from atrium.sync.sync_error import SyncError
from atrium.sync.sync_lock import sync_lock


def _forget(computer, conversation, event="forget"):
    computer.use()
    record_id = record_identity(f"synthesis/{conversation}", f"{conversation}-ep-1")
    append_ledger(forget_ledger_file(), [{"record_id": record_id, "event": event}])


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
