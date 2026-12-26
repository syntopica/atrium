"""The server applies review decisions to the memories hosted sessions saved."""

import threading

import pytest
from hosted_writer import WRITER
from initialize_server_data import initialize_server_data
from review_ledger_lines import review_ledger_lines as _ledger
from roles_by_record import roles_by_record as _roles
from server_memory import access_key, exported, marks, rows, send
from synthesis_record_id import synthesis_record_id as _id

from atrium.server.import_source_file import import_source_file
from atrium.server.maintain import maintain
from atrium.server.rebuild_index import rebuild_index

pytestmark = pytest.mark.usefixtures("unverified_writers")


def _hosted(conversation="conv", **output):
    record = exported(conversation, **output)
    record.record["writer"] = WRITER
    return record


def _server_apply(data, *decisions):
    assert import_source_file(data, "review", _ledger(*decisions))
    maintain(data, threading.Lock(), words_only=True)


def test_the_server_applies_each_changed_decision_without_a_rebuild(tmp_path):
    data = tmp_path / "data"
    initialize_server_data(data)
    hosted = _hosted()
    record_id = _id(hosted.record)
    other = exported("trusted")
    send(data, [hosted, other], access_key())
    index = data / "index.sqlite3"
    assert _roles(index)[record_id] == "unreviewed"

    seen = []
    for decisions in (["accept"], ["accept", "withdraw"], ["accept", "withdraw", "accept"]):
        _server_apply(data, *((record_id, decision) for decision in decisions))
        seen.append(_roles(index).get(record_id))
        live = rows(index)
        rebuild_index(data)
        assert rows(index) == live
    assert seen == ["synthesis", None, "synthesis"]
    assert _roles(index)[_id(other.record)] == "synthesis"
    assert (data / "synthesis" / "records" / f"{hosted.job_key}.json").exists()


def test_the_server_keeps_declarations_in_step_with_the_decision(tmp_path):
    data = tmp_path / "data"
    target = exported("trusted")
    hosted = _hosted()
    hosted.record["supersedes"] = [_id(target.record)]
    send(data, [target, hosted], access_key())
    index = data / "index.sqlite3"
    assert marks(index) == []
    _server_apply(data, (_id(hosted.record), "accept"))
    assert len(marks(index)) == 1
    _server_apply(data, (_id(hosted.record), "accept"), (_id(hosted.record), "withdraw"))
    assert marks(index) == []


def test_the_server_never_lets_it_displace_a_trusted_record(tmp_path):
    data = tmp_path / "data"
    trusted = exported("conv", model="low")
    hosted = _hosted(summary="a different claim")
    hosted.record["episode_id"] = trusted.record["episode_id"]
    send(data, [trusted], access_key("other-key", source=False))
    send(data, [hosted], access_key())
    index = data / "index.sqlite3"
    assert [row[0] for row in rows(index)] == ["synthesis"]
    assert "a different claim" not in rows(index)[0][1]


def test_a_start_after_a_crash_finishes_the_decision(tmp_path, monkeypatch):
    data = tmp_path / "data"
    hosted = _hosted()
    record_id = _id(hosted.record)
    send(data, [hosted], access_key())
    _server_apply(data, (record_id, "accept"))

    def crash(*_args, **_kwargs):
        raise OSError("interrupted")

    with monkeypatch.context() as broken:
        broken.setattr("atrium.server.index_pending.index_conversation", crash)
        _server_apply(data, (record_id, "accept"), (record_id, "withdraw"))
    assert _roles(data / "index.sqlite3")[record_id] == "synthesis"
    maintain(data, threading.Lock(), words_only=True)
    assert _roles(data / "index.sqlite3") == {}


def test_the_server_reads_no_record_when_no_decision_changed(tmp_path, monkeypatch):
    data = tmp_path / "data"
    hosted = _hosted()
    send(data, [hosted], access_key())
    decision = (_id(hosted.record), "accept")
    _server_apply(data, decision)

    def scanned(*_args):
        raise AssertionError("the registry was read")

    monkeypatch.setattr("atrium.server.apply_reviews.read_record_file", scanned)
    _server_apply(data, decision, decision)
    assert (data / "applied-reviews").exists()


def test_a_review_line_without_a_record_is_refused(tmp_path):
    data = tmp_path / "data"
    hosted = _hosted()
    send(data, [hosted], access_key())
    from atrium.server.invalid_request_error import InvalidRequestError

    with pytest.raises(InvalidRequestError):
        import_source_file(data, "review", b'{"a": 1}\n')
    maintain(data, threading.Lock(), words_only=True)
    assert [row[0] for row in rows(data / "index.sqlite3")] == ["unreviewed"]
