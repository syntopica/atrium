"""A hosted memory over 1 MiB is refused, so one answer of `/sync/hosted` can hold any."""

import pytest
from hosted_memory import MEMORY, call_remember, remembered, seeded, session_key
from server_memory import found
from sync_memory import Computer, Server

MIB = 1024 * 1024


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.delenv("ATRIUM_SERVER_KEY", raising=False)
    monkeypatch.delenv("SYNTOPICA_DATA", raising=False)
    running = Server(tmp_path / "data")
    yield running
    running.stop()


@pytest.fixture
def computer(tmp_path, monkeypatch, server):
    one = Computer(tmp_path / "one", monkeypatch)
    seeded(one, server)
    return one


def text(unit, characters):
    return (unit * (characters // len(unit))).strip()


def stored(server):
    """The record files and the hosted order of the server."""
    order = server.data / "hosted.jsonl"
    records = server.data / "synthesis" / "records"
    return sorted(records.glob("*.json")), order.read_text() if order.exists() else ""


@pytest.mark.parametrize(
    "summary",
    [text("kettle ", MIB), text("kettle password=abcdefgh1 ", MIB - 100_000)],
    ids=["over", "over_once_redacted"],
)
def test_a_memory_over_the_limit_is_refused_and_leaves_nothing(computer, server, summary):
    before = stored(server)

    key = session_key(server)
    failed, message, _ = call_remember(server, key, **{**MEMORY, "summary": summary})

    assert failed
    assert "1 MiB" in message
    assert "kettle" not in message
    assert stored(server) == before
    assert not found(server.data / "index.sqlite3", "kettle")


def test_a_memory_just_under_the_limit_reaches_a_computer(computer, server):
    receipt = remembered(server, session_key(server), summary=text("kettle ", MIB - 2000))

    assert computer.sync().received == 1
    ((*_, record_id),) = found(computer.index, "kettle")[:1]
    assert record_id == receipt["record_id"]
