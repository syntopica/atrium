"""Which key a stored record belongs to, and who may change it."""

import threading
from dataclasses import replace

import pytest
from server_memory import access_key, exported, rows, send

from atrium.ingest.record_identity import record_identity
from atrium.server import index_pending as pending
from atrium.server.add_key import add_key
from atrium.server.init_server import init_server
from atrium.server.maintain import maintain
from atrium.server.read_keys import read_keys
from atrium.server.revoke_key import revoke_key
from atrium.server.server_settings import ServerSettings
from atrium.server.wanted_records import wanted_records
from atrium.sync.record_digest import record_digest

pytestmark = pytest.mark.usefixtures("unverified_writers")


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    (tmp_path / "data").mkdir(mode=0o700)
    return tmp_path / "data"


def _index(data):
    return data / "index.sqlite3"


def _records(data):
    return sorted(path.stem for path in (data / "synthesis" / "records").glob("*.json"))


def test_only_the_source_may_send_a_memory_with_a_writer(data):
    record = exported("conv")
    record.record["writer"] = "phone"
    other = access_key("other", source=False)

    assert send(data, [record], other) == {record.job_key: "invalid"}
    assert _records(data) == []
    assert send(data, [record], access_key()) == {record.job_key: "stored"}
    assert send(data, [record], other) == {record.job_key: "held"}


def _moved(conversation_id, record):
    """``record`` as it would be under another conversation, with the same job key."""
    document = {**record.record, "conversation_id": conversation_id}
    return replace(record, record=document)


def test_the_source_takes_a_key_stored_under_another_episode(data):
    other = access_key("other", source=False)
    first = exported("wrong")
    send(data, [first], other)
    second = _moved("right", first)

    assert send(data, [second], access_key()) == {first.job_key: "stored"}
    assert [row[0] for row in rows(_index(data))] == ["synthesis"]
    assert rows(_index(data))[0][4].startswith(record_identity("synthesis/right", "wrong-ep-1"))
    assert send(data, [first], other) == {first.job_key: "invalid"}


def test_a_crash_while_a_key_moves_leaves_neither_conversation_stale(data, monkeypatch):
    first = exported("wrong")
    send(data, [first])
    real = pending.index_conversation
    monkeypatch.setattr(pending, "index_conversation", lambda *args: (_ for _ in ()).throw(OSError))
    with pytest.raises(OSError):
        send(data, [_moved("right", first)])
    monkeypatch.setattr(pending, "index_conversation", real)

    maintain(data, threading.Lock(), words_only=True)

    (row,) = rows(_index(data))
    assert row[4].startswith(record_identity("synthesis/right", "wrong-ep-1"))


def test_nobody_moves_the_key_of_a_memory_with_a_writer(data):
    first = exported("conv")
    first.record["writer"] = "phone"
    send(data, [first])

    assert send(data, [_moved("other", first)]) == {first.job_key: "invalid"}


def test_the_source_becomes_the_owner_of_what_it_also_holds(data):
    other, source = access_key("other", source=False), access_key()
    record = exported("conv")
    digests = {record.job_key: record_digest(record)}
    send(data, [record], other)
    assert wanted_records(data, digests, source) == [record.job_key]

    assert send(data, [record], source) == {record.job_key: "held"}

    assert wanted_records(data, digests, source) == []
    changed = exported("conv", project="elsewhere")
    assert send(data, [changed], other) == {record.job_key: "held"}


def test_what_an_earlier_source_key_sent_stays_as_it_is(data):
    init_server(
        data,
        ServerSettings("0" * 32, "https://memory.example.com", 8765, None, words_only=True),
    )
    (first,) = read_keys(data).values()
    record = exported("conv")
    send(data, [record], first)
    revoke_key(data, "source")
    add_key(data, "laptop", frozenset({"sync"}), source=True)
    (second,) = read_keys(data).values()
    stored = data / "synthesis" / "records" / f"{record.job_key}.json"
    before = stored.read_bytes()

    assert wanted_records(data, {record.job_key: record_digest(record)}, second) == []
    assert send(data, [record], second) == {record.job_key: "held"}
    assert stored.read_bytes() == before
    changed = exported("conv", project="elsewhere")
    assert wanted_records(data, {record.job_key: record_digest(changed)}, second) == [
        record.job_key
    ]
    assert send(data, [changed], second) == {record.job_key: "stored"}
