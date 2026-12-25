"""What cannot be stored or trusted: unwritable text, bad answers, lost lines, removed memories."""

import json
import threading
from urllib.error import HTTPError

import pytest
from hosted_memory import MEMORY, call_remember, remembered, seeded, session_key
from server_memory import PROJECT, access_key, exported, found, rows, send
from sync_memory import Computer, Server

from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.remember.build_remembered_record import build_remembered_record
from atrium.server.hosted_since import hosted_since
from atrium.server.maintain import maintain
from atrium.server.save_hosted_memory import save_hosted_memory
from atrium.store.open_store import open_store
from atrium.sync import receive_hosted as receiver
from atrium.sync.exported_record import ExportedRecord
from atrium.sync.sync_error import SyncError
from atrium.sync.verified_hosted_record import verified_hosted_record

LONE = "\ud800"
OUTPUT = {"title": "Kettle", "summary": "The kettle.", "facts": ["blue"], "open_ends": ["lid"]}
WRITER = {"key": "k1", "name": "cloud"}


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
    seeded(one, server)
    return one


def _record():
    record = build_remembered_record(OUTPUT, PROJECT, [], "2026-10-01T00:00:00Z", WRITER)
    del record["output_sha256"]
    return record


def _spoiled(field):
    record = _record()
    if field in ("title", "summary"):
        record["output"] = {**OUTPUT, field: f"x{LONE}"}
    elif field in ("facts", "open_ends"):
        record["output"] = {**OUTPUT, field: [f"x{LONE}"]}
    elif field == "workspace":
        record["workspace"] = f"x{LONE}"
    elif field in ("key", "name"):
        record["writer"] = {**WRITER, field: f"x{LONE}"}
    else:
        separator = LONE if field == "authored_at surrogate" else "\n"
        record["authored_at"] = f"2026-10-01{separator}00:00:00"
    return record


FIELDS = ["title", "summary", "facts", "open_ends", "workspace", "key", "name"]


@pytest.mark.parametrize("field", [*FIELDS, "authored_at surrogate", "authored_at newline"])
def test_a_record_that_cannot_be_written_is_refused(field):
    with pytest.raises(ValueError):
        verified_hosted_record(_spoiled(field))


@pytest.mark.parametrize("field", ["authored_at surrogate", "authored_at newline", "title"])
def test_the_server_answers_invalid_for_it(tmp_path, field):
    record = _spoiled(field)
    sent = ExportedRecord(record["job_key"], record, PROJECT)

    assert send(tmp_path / "data", [sent], access_key()) == {record["job_key"]: "invalid"}


@pytest.mark.parametrize(
    "arguments",
    [{"title": f"x{LONE}"}, {"project": f"x{LONE}"}, {f"x{LONE}": "y"}],
    ids=["title", "project", "argument name"],
)
def test_a_surrogate_in_the_request_is_a_parse_error(computer, server, arguments):
    with pytest.raises(HTTPError) as refused:
        call_remember(server, session_key(server), **{**MEMORY, **arguments})

    assert refused.value.code == 400
    assert b"Parse error" in refused.value.read()
    assert not (server.data / "hosted.jsonl").exists()


@pytest.mark.parametrize("name", ["facts", "open_ends"])
def test_remember_refuses_a_surrogate_inside_a_list_sent_as_text(computer, server, caplog, name):
    # The library reads a list given as a JSON string, and lets the surrogate through.
    arguments = {**MEMORY, name: json.dumps([f"x{LONE}"])}

    failed, text, _ = call_remember(server, session_key(server), **arguments)

    assert failed
    assert "cannot be stored" in text
    assert "remember failed" not in caplog.text
    assert not (server.data / "hosted.jsonl").exists()


def test_a_bad_record_between_two_good_ones_costs_only_itself(computer, server, monkeypatch):
    key = session_key(server)
    for title in ("First", "Second", "Third"):
        remembered(server, key, title=title)
    real = receiver.server_request

    def spoiling(*args):
        answer = real(*args)
        if len(answer["records"]) == 3:
            answer["records"][1]["record"]["authored_at"] = f"2026-10-01{LONE}00:00:00"
        return answer

    monkeypatch.setattr(receiver, "server_request", spoiling)

    report = computer.sync()

    assert (report.received, report.refused) == (2, {"hosted": 1})
    assert found(computer.index, "First")
    assert found(computer.index, "Third")
    assert list((computer.state / "synthesis").rglob("*.tmp-*")) == []
    assert json.loads(computer.saved())["hosted_after"] == 3


def _answers(monkeypatch, answer):
    """Make the server answer ``answer(after)`` to the hosted question, twenty times at most."""
    real, asked = receiver.server_request, []

    def fake(connection, method, path, *body):
        if not path.startswith("/sync/hosted"):
            return real(connection, method, path, *body)
        asked.append(path)
        assert len(asked) < 20, "the pass does not end"
        return answer(int(path.rsplit("=", 1)[1]))

    monkeypatch.setattr(receiver, "server_request", fake)


@pytest.mark.parametrize(
    "answer",
    [
        lambda _: {"last": 10**18, "records": []},
        lambda _: {"last": True, "records": []},
        lambda _: {"last": -1, "records": []},
    ],
    ids=["huge", "bool", "negative"],
)
def test_a_bad_answer_ends_the_pass_and_the_next_one_works(computer, server, monkeypatch, answer):
    remembered(server, session_key(server))
    with monkeypatch.context() as hostile:
        _answers(hostile, answer)
        with pytest.raises(SyncError, match="not understood"):
            computer.sync()

    computer.sync()

    assert found(computer.index, "kettle")


@pytest.mark.parametrize("records", [[], [None]], ids=["no records", "junk"])
def test_an_endless_answer_is_bounded_and_the_pass_still_sends(
    computer, server, monkeypatch, records
):
    remembered(server, session_key(server))
    computer.use()
    append_ledger(forget_ledger_file(), [{"record_id": "a" * 64, "event": "forget"}])

    with monkeypatch.context() as hostile:
        hostile.setattr(receiver, "HOSTED_ASKS", 3)
        _answers(hostile, lambda after: {"last": after + 1, "records": records})
        computer.sync()

    assert "a" * 64 in (server.data / "forget" / "ledger.jsonl").read_text()

    computer.sync()

    assert found(computer.index, "kettle")


def test_a_list_longer_than_one_pass_arrives_over_two(computer, server, monkeypatch):
    key = session_key(server)
    for title in ("First", "Second", "Third"):
        remembered(server, key, title=title)
    monkeypatch.setattr("atrium.server.hosted_since._ANSWER_RECORDS", 1)
    monkeypatch.setattr(receiver, "HOSTED_ASKS", 2)

    assert computer.sync().received == 2
    assert computer.sync().received == 1
    assert all(found(computer.index, title) for title in ("First", "Second", "Third"))


@pytest.mark.parametrize("removal", ["forgotten", "excluded", "withdrawn"])
def test_a_memory_the_server_keeps_out_is_not_offered(computer, server, removal):
    receipt = remembered(server, session_key(server))
    (record,) = [item["record"] for item in hosted_since(server.data, 0)[1]]
    environ = {"ATRIUM_STATE": str(server.data)}
    if removal == "forgotten":
        event = {"record_id": receipt["record_id"], "event": "forget"}
        append_ledger(forget_ledger_file(environ), [event])
    elif removal == "excluded":
        (server.data / "erased-conversations.txt").write_text(record["conversation_id"] + "\n")
    else:
        (server.data / "reviewed.json").write_text(json.dumps({receipt["record_id"]: "withdraw"}))

    # The record file is still there: removal runs later, and never for a withdrawn one.
    last, offered = hosted_since(server.data, 0)

    assert (last, len(offered)) == (1, int(removal == "withdrawn"))


def test_a_start_adds_the_line_a_crash_lost_once(tmp_path, monkeypatch):
    data = tmp_path / "data"
    send(data, [exported("seed")])
    connection = open_store(data / "index.sqlite3")

    def crash(*_args):
        raise OSError("interrupted")

    with monkeypatch.context() as broken:
        broken.setattr("atrium.server.index_pending.note_hosted", crash)
        with pytest.raises(OSError, match="interrupted"):
            save_hosted_memory(
                data, connection, {"title": "Kettle", "summary": "Shelf."}, PROJECT, access_key()
            )
    connection.close()
    assert not (data / "hosted.jsonl").exists()

    for _ in range(2):
        maintain(data, threading.Lock(), words_only=True)

    assert len((data / "hosted.jsonl").read_text().splitlines()) == 1
    assert sorted(row[0] for row in rows(data / "index.sqlite3")) == ["synthesis", "unreviewed"]


def test_full_receives_the_hosted_memories_again(computer, server):
    remembered(server, session_key(server))
    state = computer.state / "sync" / "state.json"
    state.write_text(json.dumps({**json.loads(state.read_text()), "hosted_after": 1}))

    assert computer.sync().received == 0
    assert computer.sync(full=True).received == 1
    assert found(computer.index, "kettle")
