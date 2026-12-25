"""`remember` on the hosted server: who wrote it, what is stored, what is refused."""

import json

import pytest
from hosted_memory import (
    MEMORY,
    call_remember,
    in_project,
    remembered,
    rpc,
    seeded,
    session_key,
)
from server_memory import PROJECT, found
from sync_memory import Computer, Server

from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.remember.remember import remember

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
    seeded(one, server)
    return one


def _record(server, job_key):
    return json.loads((server.data / "synthesis" / "records" / f"{job_key}.json").read_text())


def _records(server):
    return [
        json.loads(path.read_text())
        for path in sorted((server.data / "synthesis" / "records").glob("*.json"))
    ]


def _hosted(server):
    return [record for record in _records(server) if "writer" in record]


def test_a_hosted_memory_reaches_two_computers_unreviewed(tmp_path, monkeypatch, computer, server):
    receipt = remembered(server, session_key(server))
    assert found(server.data / "index.sqlite3", "kettle")[0][0] == "unreviewed"
    two = Computer(tmp_path / "two", monkeypatch)
    two.records()
    two.connect(server, session_key(server, "two", ("sync",)))

    for one in (computer, two):
        report = one.sync()
        ((role, _, workspace, _, record_id),) = found(one.index, "kettle")
        assert (role, workspace, record_id) == ("unreviewed", PROJECT, receipt["record_id"])
        assert report.received == 1
    computer.sync()
    server.requests.clear()
    for one in (computer, two):
        report = one.sync()
        assert (report.sent, report.received, report.refused) == (0, 0, {})
    assert server.posts("/sync/records") == 0


def test_the_writer_comes_from_the_key_and_not_from_the_caller(computer, server):
    key = session_key(server, "Phone session")

    failed, text, _ = call_remember(server, key, **MEMORY, writer={"key": "x", "name": "owner"})

    assert failed
    assert "writer" in text
    assert _hosted(server) == []
    remembered(server, key)
    (record,) = _hosted(server)
    assert record["writer"]["name"] == "Phone session"
    assert set(record["writer"]) == {"key", "name"}
    assert "output_sha256" not in record


def test_remember_needs_its_permission(computer, server):
    key = session_key(server, "reader", ("read",))

    failed, text, _ = call_remember(server, key, **MEMORY)

    assert failed
    assert "remember permission" in text
    assert _hosted(server) == []


def test_remember_takes_no_supersedes_and_no_path(computer, server):
    tools = rpc(server, session_key(server), "tools/list", {})["tools"]

    (tool,) = [tool for tool in tools if tool["name"] == "remember"]

    assert set(tool["inputSchema"]["properties"]) == {
        "project",
        "title",
        "summary",
        "facts",
        "open_ends",
    }


def test_a_credential_in_a_hosted_memory_is_redacted_before_it_is_stored(computer, server):
    remembered(
        server,
        session_key(server),
        summary=f"token {SECRET}",
        facts=[f"export TOKEN={SECRET}"],
    )

    stored = [path.read_bytes() for path in server.data.rglob("*") if path.is_file()]
    assert len(stored) > 3
    assert not [content for content in stored if SECRET.encode() in content]


def test_the_receipt_says_it_waits_for_review_and_a_repeat_keeps_the_first_date(computer, server):
    key = session_key(server)
    first = remembered(server, key)
    (before,) = _hosted(server)

    again = remembered(server, key)

    assert set(first) == {"record_id", "existed", "project", "review"}
    assert "review" in first["review"]
    assert (first["existed"], again["existed"]) == (False, True)
    assert (first["record_id"], first["project"]) == (again["record_id"], PROJECT)
    assert _hosted(server) == [before]
    lines = (server.data / "hosted.jsonl").read_text().splitlines()
    assert [list(json.loads(line)) for line in lines] == [["job_key"]]


def test_the_same_statement_from_the_owner_and_from_a_hosted_session_are_two_records(
    computer, server
):
    computer.use()
    local = remember(
        {"title": MEMORY["title"], "summary": MEMORY["summary"]},
        PROJECT,
        supersedes=[],
        registry=computer.state / "synthesis",
        index=computer.index,
        embedder=None,
    )
    hosted = remembered(server, session_key(server))

    computer.sync()

    assert local["record_id"] != hosted["record_id"]
    assert sorted(row[0] for row in found(computer.index, "kettle")) == [
        "synthesis",
        "unreviewed",
    ]


def test_a_forgotten_statement_is_refused_without_quoting_it(computer, server):
    key = session_key(server)
    receipt = remembered(server, key)
    computer.use()
    append_ledger(
        forget_ledger_file(),
        [{"record_id": receipt["record_id"], "event": "forget"}],
    )
    computer.sync()

    failed, text, _ = call_remember(server, key, **MEMORY)

    assert failed
    assert "forgotten" in text
    assert "kettle" not in text.lower()
    assert "indexable" not in text


def test_an_unexpected_failure_logs_and_answers_the_type_only(
    computer, server, monkeypatch, caplog
):
    def broken(*arguments, **options):
        raise OSError("secret path and kettle text")

    monkeypatch.setattr("atrium.server.tools.hosted_remember.save_hosted_memory", broken)

    failed, text, _ = call_remember(server, session_key(server), **MEMORY)

    assert failed
    assert "kettle" not in text
    assert "OSError" in caplog.text
    assert "kettle" not in caplog.text


def test_an_ambiguous_project_returns_the_candidates(computer, server):
    computer.records(
        in_project("a", "/srv/red/shop"),
        in_project("b", "/srv/blue/shop"),
    )
    computer.sync()
    key = session_key(server)

    failed, text, _ = call_remember(server, key, **{**MEMORY, "project": "shop"})

    assert failed
    assert "/srv/blue/shop" in text
    assert "/srv/red/shop" in text
    assert remembered(server, key, project="/srv/red/shop")["project"] == "/srv/red/shop"


def test_an_unknown_project_is_refused_without_listing_the_others(computer, server):
    failed, text, _ = call_remember(server, session_key(server), **{**MEMORY, "project": "nope"})

    assert failed
    assert "no project" in text
    assert "demo" not in text
