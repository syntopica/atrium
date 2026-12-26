"""What the server does with the ledgers, exclusions and recipes a source computer sends."""

import json
import threading

import pytest
from initialize_server_data import initialize_server_data
from received_data_fixture import received_data_fixture  # noqa: F401
from served_index_path import served_index_path as _index
from server_memory import access_key, exported, found, marks, rows, send
from stored_record_keys import stored_record_keys as _records

from atrium.ingest.record_identity import record_identity
from atrium.server.import_source_file import import_source_file
from atrium.server.invalid_request_error import InvalidRequestError
from atrium.server.maintain import maintain
from atrium.server.remove_unwanted import remove_unwanted
from atrium.server.wanted_records import wanted_records

FORGET = {"record_id": record_identity("synthesis/conv", "conv-ep-1"), "event": "forget"}


RESTORE = {**FORGET, "event": "restore"}


def _ledger(data, *events):
    content = "".join(json.dumps(event) + "\n" for event in events).encode()
    return import_source_file(data, "forget", content)


def test_a_forgotten_record_is_deleted_and_refused_when_sent_again(data):
    record = exported("conv")
    send(data, [record, exported("keep")])
    assert _ledger(data, FORGET)
    # Before the removal ran, a new send must not bring the row back.
    assert send(data, [record]) == {record.job_key: "forgotten"}
    assert wanted_records(data, {record.job_key: "0" * 64}, access_key()) == []

    remove_unwanted(data)

    assert record.job_key not in _records(data)
    assert found(_index(data), "conv") == []
    assert len(found(_index(data), "keep")) == 1
    assert send(data, [record]) == {record.job_key: "forgotten"}


def test_a_restored_record_is_accepted_again(data):
    record = exported("conv")
    send(data, [record])
    _ledger(data, FORGET)
    remove_unwanted(data)
    _ledger(data, FORGET, RESTORE)

    assert send(data, [record]) == {record.job_key: "stored"}
    assert len(found(_index(data), "conv")) == 1


def test_an_excluded_conversation_leaves_the_registry_and_the_index(data):
    records = [exported("robot", "ep-1"), exported("robot", "ep-2"), exported("keep")]
    send(data, records)
    assert import_source_file(data, "excluded", b"robot\n")

    remove_unwanted(data)

    assert _records(data) == [records[2].job_key]
    assert found(_index(data), "robot") == []
    assert send(data, records[:1]) == {records[0].job_key: "excluded"}


def test_a_deletion_accepted_before_a_crash_is_applied_at_the_next_start(data):
    record = exported("conv")
    send(data, [record])
    _ledger(data, FORGET)

    maintain(data, threading.Lock(), words_only=True)

    assert _records(data) == []
    assert rows(_index(data)) == []


def test_maintenance_of_an_untouched_folder_creates_nothing(data):
    maintain(data, threading.Lock(), words_only=False)

    assert list(data.iterdir()) == []


def test_new_recipes_rebuild_which_record_of_an_episode_is_served(data):
    initialize_server_data(data)
    first = exported("conv", model="model-a", summary="answer of a")
    second = exported("conv", model="model-b", summary="answer of b")
    import_source_file(data, "recipes", b'{"model_priority": ["model-a"]}')
    send(data, [first, second])
    maintain(data, threading.Lock(), words_only=True)
    assert len(found(_index(data), "answer of a")) == 1

    import_source_file(data, "recipes", b'{"model_priority": ["model-b"]}')
    maintain(data, threading.Lock(), words_only=True)

    assert found(_index(data), "answer of a") == []
    assert len(found(_index(data), "answer of b")) == 1


def test_a_shorter_ledger_is_refused(data):
    ledger = data / "forget" / "ledger.jsonl"
    assert _ledger(data, FORGET, RESTORE)
    before = ledger.read_bytes()

    assert not _ledger(data, FORGET)
    assert ledger.read_bytes() == before
    assert import_source_file(data, "review", b'{"record_id":"a","event":"accept"}\n')
    assert not import_source_file(data, "review", b"")


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("forget", b"not json\n"),
        ("forget", b'{"event": "forget"}\n'),
        ("forget", b'{"record_id": "a", "event": "forget"}'),
        ("review", b"[1]\n"),
        ("excluded", b"\xff\n"),
        ("recipes", b'{"model_priority": "x"}'),
        ("../keys", b""),
    ],
)
def test_a_source_file_that_would_break_the_server_is_not_stored(data, name, content):
    with pytest.raises(InvalidRequestError):
        import_source_file(data, name, content)

    assert [path for path in data.rglob("*") if path.is_file() and path.suffix != ".lock"] == []


def test_a_correction_marks_what_it_supersedes(data):
    old = exported("old")
    target = record_identity("synthesis/old", "old-ep-1")
    new = exported("new")
    new.record["supersedes"] = [target]
    send(data, [old, new])

    by = record_identity("synthesis/new", "new-ep-1")
    assert marks(_index(data)) == [(target, by, "2026-10-01T00:00:00Z")]
    _ledger(data, {"record_id": record_identity("synthesis/new", "new-ep-1"), "event": "forget"})
    remove_unwanted(data)
    assert marks(_index(data)) == []


def test_one_failing_step_does_not_stop_a_removal(data):
    record = exported("conv")
    send(data, [record])
    _ledger(data, FORGET)
    (data / "unindexed.json").write_text("damaged")

    maintain(data, threading.Lock(), words_only=True)

    assert _records(data) == []


def test_a_failing_removal_does_not_stop_the_recipes(data, monkeypatch):
    from atrium.server import maintain as module

    ran = []
    monkeypatch.setattr(module, "remove_unwanted", lambda _: (_ for _ in ()).throw(OSError))
    monkeypatch.setattr(module, "rebuild_index", ran.append)
    _ledger(data, FORGET)
    import_source_file(data, "recipes", b'{"model_priority": []}')

    maintain(data, threading.Lock(), words_only=True)

    assert ran == [data]
