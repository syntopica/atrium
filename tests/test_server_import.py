"""What the server does with the records and ledgers computers send."""

import json
import threading
from dataclasses import replace

import pytest
from received_data_fixture import received_data_fixture  # noqa: F401
from served_index_path import served_index_path as _index
from server_memory import PROJECT, access_key, exported, found, marks, rows, send
from stored_record_keys import stored_record_keys as _records

from atrium.ingest.record_identity import record_identity
from atrium.server import index_pending as pending
from atrium.server.maintain import maintain
from atrium.server.valid_job_key import valid_job_key
from atrium.server.wanted_records import wanted_records
from atrium.sync.record_digest import record_digest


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


@pytest.mark.usefixtures("unverified_writers")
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


@pytest.mark.parametrize("order", ["valid first", "invalid first"])
def test_an_invalid_item_does_not_hide_the_answer_for_the_same_key(data, order):
    good, bad = exported("conv"), exported("conv")
    bad.record["output"] = "text"
    batch = [good, bad] if order == "valid first" else [bad, good]

    assert send(data, batch) == {good.job_key: "stored"}


def test_a_job_key_that_is_no_job_key_is_not_echoed(data):
    record = exported("conv")

    assert send(data, [replace(record, job_key="\ud800")]) == {"": "invalid"}
