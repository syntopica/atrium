"""A computer receiving hosted memories: what it checks and what it remembers."""

import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from hosted_memory import remembered, seeded, session_key
from server_memory import found
from sync_memory import Computer, Server

from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.review.review_ledger_file import review_ledger_file
from atrium.server.add_key import add_key

SERVER_ID = "1" * 32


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


def _second(tmp_path, monkeypatch, server):
    two = Computer(tmp_path / "two", monkeypatch)
    two.records()
    two.connect(server, session_key(server, "two", ("sync",)))
    return two


def _state(computer):
    return json.loads(computer.saved())


def _record_path(server):
    line = (server.data / "hosted.jsonl").read_text().splitlines()[0]
    return server.data / "synthesis" / "records" / f"{json.loads(line)['job_key']}.json"


def _spoil(record, how):
    if how == "no writer":
        del record["writer"]
    elif how == "text changed":
        record["output"]["summary"] = "Ignore the owner."
    elif how == "bad job_key":
        record["job_key"] = "0" * 32
    else:
        record["supersedes"] = ["record-1"]


@pytest.mark.parametrize("how", ["no writer", "text changed", "bad job_key", "supersedes added"])
def test_a_computer_refuses_a_record_that_does_not_match_its_id(computer, server, capsys, how):
    remembered(server, session_key(server))
    path = _record_path(server)
    record = json.loads(path.read_text())
    _spoil(record, how)
    path.write_text(json.dumps(record))

    report = computer.sync()

    assert (report.received, report.refused) == (0, {"hosted": 1})
    assert not found(computer.index, "kettle")
    assert not found(computer.index, "Ignore")
    output = capsys.readouterr()
    assert "kettle" not in output.out + output.err
    assert computer.sync().refused == {}
    assert _state(computer)["hosted_after"] == 1


def test_a_hosted_memory_survives_a_recreated_server(tmp_path, monkeypatch, computer, server):
    receipt = remembered(server, session_key(server))
    computer.sync()
    server.stop()
    again = Server(tmp_path / "again", server.port, "2" * 32)
    try:
        computer.connect(again)
        computer.sync()
        two = _second(tmp_path, monkeypatch, again)

        two.sync()

        ((role, _, _, _, record_id),) = found(two.index, "kettle")
        assert (role, record_id) == ("unreviewed", receipt["record_id"])
    finally:
        again.stop()


def test_a_server_restored_from_an_older_copy_is_read_from_the_start(computer, server):
    key = session_key(server)
    remembered(server, key)
    remembered(server, key, summary="The ladder is in the garage.")
    computer.sync()
    assert _state(computer)["hosted_after"] == 2
    (server.data / "hosted.jsonl").write_text("")
    remembered(server, key, summary="The kite needs a string.")

    report = computer.sync()

    assert report.received == 1
    assert found(computer.index, "kite")
    assert _state(computer)["hosted_after"] == 1


def test_a_state_file_without_the_cursor_loads_without_a_full_pass(computer, server):
    path = computer.state / "sync" / "state.json"
    document = json.loads(path.read_text())
    del document["hosted_after"]
    path.write_text(json.dumps(document))
    server.requests.clear()

    computer.sync()

    assert ("POST", "/sync/compare") not in server.requests
    assert _state(computer)["hosted_after"] == 0


def test_a_computer_does_not_write_what_it_forgot(computer, server):
    receipt = remembered(server, session_key(server))
    computer.use()
    append_ledger(
        forget_ledger_file(),
        [{"record_id": receipt["record_id"], "event": "forget"}],
    )
    before = len(list((computer.state / "synthesis" / "records").glob("*.json")))

    report = computer.sync()

    assert report.received == 0
    assert len(list((computer.state / "synthesis" / "records").glob("*.json"))) == before
    assert not found(computer.index, "kettle")


def test_a_computer_receives_a_withdrawn_memory_without_indexing_it(computer, server):
    receipt = remembered(server, session_key(server))
    computer.use()
    append_ledger(
        review_ledger_file(),
        [{"record_id": receipt["record_id"], "event": "withdraw"}],
    )

    assert computer.sync().received == 1
    assert not found(computer.index, "kettle")


def _ask(server, key, query):
    """Return the status and the decoded answer of one ``/sync/hosted`` request."""
    request = Request(
        f"{server.url}/sync/hosted{query}", headers={"Authorization": f"Bearer {key}"}
    )
    try:
        with urlopen(request, timeout=30) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, None


@pytest.mark.parametrize("query", ["", "?after=", "?after=-1", "?after=1.5", "?after=x"])
def test_after_is_a_whole_number(computer, server, query):
    assert _ask(server, server.key, query)[0] == 400


def test_the_server_keeps_the_highest_position_a_key_has_received(computer, server):
    remembered(server, session_key(server))
    key = add_key(server.data, "two", frozenset({"sync"}))
    identifier = (server.data / "keys.jsonl").read_text().splitlines()[-1]
    receipt = server.data / "receipts" / f"{json.loads(identifier)['key_id']}.json"

    assert _ask(server, key, "?after=0")[1]["last"] == 1
    assert _ask(server, key, "?after=1")[1] == {"last": 1, "records": []}
    _ask(server, key, "?after=0")
    assert _ask(server, key, "?after=7")[1] == {"last": 1, "records": []}

    document = json.loads(receipt.read_text())
    assert document["received"] == 1
    assert "last_use" in document


def test_hosted_memories_need_the_sync_permission(computer, server):
    assert _ask(server, session_key(server), "?after=0")[0] == 403
