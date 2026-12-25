"""What the server does with the records and ledgers computers send."""

import json
import threading
from dataclasses import replace

import pytest
from server_memory import PROJECT, access_key, exported, found, marks, rows, send

from atrium.ingest.record_identity import record_identity
from atrium.server import index_pending as pending
from atrium.server.import_source_file import import_source_file
from atrium.server.invalid_request_error import InvalidRequestError
from atrium.server.maintain import maintain
from atrium.server.remove_unwanted import remove_unwanted
from atrium.server.valid_job_key import valid_job_key
from atrium.server.wanted_records import wanted_records
from atrium.sync.record_digest import record_digest

FORGET = {"record_id": record_identity("synthesis/conv", "conv-ep-1"), "event": "forget"}
RESTORE = {**FORGET, "event": "restore"}


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    (tmp_path / "data").mkdir(mode=0o700)
    return tmp_path / "data"


def _index(data):
    return data / "index.sqlite3"


def _records(data):
    return sorted(path.stem for path in (data / "synthesis" / "records").glob("*.json"))


def _ledger(data, *events):
    content = "".join(json.dumps(event) + "\n" for event in events).encode()
    return import_source_file(data, "forget", content)


def test_two_episodes_of_one_conversation_sent_apart_are_both_found(data):
    send(data, [exported("conv", "ep-1")])
    send(data, [exported("conv", "ep-2")])

    assert len(found(_index(data), "ep-1")) == 1
    assert len(found(_index(data), "ep-2")) == 1


def test_records_stored_but_not_indexed_are_found_after_the_same_send(data, monkeypatch):
    real = pending.index_conversation

    def broken(*args):
        monkeypatch.setattr(pending, "index_conversation", real)
        raise OSError("disk full")

    monkeypatch.setattr(pending, "index_conversation", broken)
    record = exported("conv")
    with pytest.raises(OSError, match="disk full"):
        send(data, [record])
    assert found(_index(data), "conv") == []

    assert send(data, [record]) == {record.job_key: "held"}
    assert len(found(_index(data), "conv")) == 1


def test_an_interrupted_send_is_indexed_at_the_next_start(data, monkeypatch):
    real = pending.index_conversation
    monkeypatch.setattr(pending, "index_conversation", lambda *args: (_ for _ in ()).throw(OSError))
    with pytest.raises(OSError):
        send(data, [exported("conv")])
    monkeypatch.setattr(pending, "index_conversation", real)

    maintain(data, threading.Lock(), words_only=True)

    assert len(found(_index(data), "conv")) == 1


def test_the_source_project_stays_when_another_computer_disagrees(data):
    mine = exported("conv", project="[HOME]/p/one")
    theirs = exported("conv", project="[HOME]/p/two")
    other = access_key("other", source=False)
    send(data, [mine])

    assert send(data, [theirs], other) == {mine.job_key: "held"}
    assert [row[2] for row in rows(_index(data))] == ["[HOME]/p/one"]
    assert wanted_records(data, {mine.job_key: record_digest(theirs)}, other) == []
    assert wanted_records(data, {mine.job_key: record_digest(theirs)}, access_key()) == [
        mine.job_key
    ]


def test_a_computer_replaces_what_it_sent_and_the_source_replaces_anything(data):
    other, third = access_key("other", source=False), access_key("third", source=False)
    first, second = exported("conv", project="a"), exported("conv", project="b")

    assert send(data, [first], other) == {first.job_key: "stored"}
    assert send(data, [second], third) == {first.job_key: "held"}
    assert send(data, [second], other) == {first.job_key: "stored"}
    assert send(data, [first], access_key()) == {first.job_key: "stored"}


def test_a_replaced_record_drops_the_mark_it_no_longer_declares(data):
    old, new = exported("old"), exported("new")
    new.record["supersedes"] = [record_identity("synthesis/old", "old-ep-1")]
    send(data, [old, new])

    send(data, [exported("new")])

    assert marks(_index(data)) == []


def test_a_memory_a_hosted_session_wrote_is_never_replaced(data):
    hosted = exported("conv")
    hosted.record["writer"] = "phone"
    send(data, [hosted])

    assert send(data, [exported("conv")]) == {hosted.job_key: "held"}


def test_the_stored_record_names_its_project_and_sender_and_is_private(data):
    record = exported("conv")
    send(data, [record], access_key("laptop"))
    path = data / "synthesis" / "records" / f"{record.job_key}.json"
    stored = json.loads(path.read_text())

    assert (stored["workspace"], stored["received_from"]) == (PROJECT, "laptop")
    assert path.stat().st_mode & 0o777 == 0o600
    assert record_digest(replace(record, record=stored)) == record_digest(record)


def test_wanted_names_the_missing_and_the_changed_only(data):
    held, missing = exported("held"), exported("missing")
    send(data, [held])
    digests = {r.job_key: record_digest(r) for r in (held, missing)}
    digests["../../etc/x"] = "0" * 64

    assert wanted_records(data, digests, access_key()) == [missing.job_key]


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


@pytest.mark.parametrize("job_key", ["../../etc/x", "A" * 32, "", "a" * 31, "a" * 32 + "\n", None])
def test_a_job_key_that_is_not_32_hex_is_invalid_and_writes_nothing(data, job_key):
    record = exported("conv")
    record.record["job_key"] = job_key

    result = send(data, [replace(record, job_key=job_key)])

    assert not valid_job_key(job_key)
    assert list(result.values()) == ["invalid"]
    assert _records(data) == []


def _broken(**changes):
    record = exported("bad")
    record.record.update(changes)
    return record


@pytest.mark.parametrize(
    "bad",
    [
        _broken(output="text"),
        _broken(output={"title": 3}),
        _broken(output={"facts": "one"}),
        _broken(output={"summary": "lone \ud800"}),
        _broken(conversation_id=""),
        _broken(episode_id=["x"]),
        _broken(model_requested=["x"]),
        _broken(supersedes="x"),
        _broken(authored_at=1),
        replace(exported("bad"), project=7),
    ],
)
def test_one_bad_record_does_not_stop_the_other_199(data, bad):
    good = [exported(f"conv-{number}") for number in range(199)]

    results = send(data, [*good[:100], bad, *good[100:]])

    assert results.pop(bad.job_key) == "invalid"
    assert set(results.values()) == {"stored"}
    assert len(rows(_index(data))) == 199


def test_a_symlinked_records_folder_leads_no_write_outside(data, tmp_path):
    (tmp_path / "outside").mkdir()
    (data / "synthesis").mkdir()
    (data / "synthesis" / "records").symlink_to(tmp_path / "outside")

    with pytest.raises(OSError, match="outside"):
        send(data, [exported("conv")])

    assert list((tmp_path / "outside").iterdir()) == []


def test_a_shorter_ledger_is_refused(data):
    ledger = data / "forget" / "ledger.jsonl"
    assert _ledger(data, FORGET, RESTORE)
    before = ledger.read_bytes()

    assert not _ledger(data, FORGET)
    assert ledger.read_bytes() == before
    assert import_source_file(data, "review", b'{"a": 1}\n')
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


@pytest.mark.parametrize("order", ["valid first", "invalid first"])
def test_an_invalid_item_does_not_hide_the_answer_for_the_same_key(data, order):
    good, bad = exported("conv"), exported("conv")
    bad.record["output"] = "text"
    batch = [good, bad] if order == "valid first" else [bad, good]

    assert send(data, batch) == {good.job_key: "stored"}


def test_a_job_key_that_is_no_job_key_is_not_echoed(data):
    record = exported("conv")

    assert send(data, [replace(record, job_key="\ud800")]) == {"": "invalid"}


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
