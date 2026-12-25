"""The server index never disagrees with the decisions it records as applied."""

import json
import threading

import pytest
from server_memory import access_key, exported, rows, send

from atrium.ingest.record_identity import record_identity
from atrium.review.choose_reviewed_records import choose_reviewed_records
from atrium.server.import_source_file import import_source_file
from atrium.server.maintain import maintain
from atrium.server.mark_pending import mark_pending
from atrium.server.rebuild_index import rebuild_index


def _hosted():
    record = exported("conv")
    record.record["writer"] = {"key": "hosted-key", "name": "cloud"}
    return record


def _ledger(record_id, *events):
    return "".join(
        json.dumps({"record_id": record_id, "event": event}) + "\n" for event in events
    ).encode()


def _server_apply(data, record_id, *events):
    assert import_source_file(data, "review", _ledger(record_id, *events))
    maintain(data, threading.Lock(), words_only=True)


def _roles(data):
    return {row[4]: row[0] for row in rows(data / "index.sqlite3")}


@pytest.fixture
def withdrawn(tmp_path):
    data = tmp_path / "data"
    hosted = _hosted()
    record = hosted.record
    record_id = record_identity(f"synthesis/{record['conversation_id']}", record["episode_id"])
    send(data, [hosted], access_key())
    return data, record_id


def _reverted(data, record_id):
    _server_apply(data, record_id, "withdraw", "accept", "withdraw")
    assert record_id not in _roles(data)


def test_a_decision_reverted_while_another_is_applied_is_not_lost(withdrawn, monkeypatch):
    data, record_id = withdrawn

    def accept_arrives(*args, **kwargs):
        mark_pending(*args, **kwargs)
        assert import_source_file(data, "review", _ledger(record_id, "withdraw", "accept"))

    with monkeypatch.context() as during:
        during.setattr("atrium.server.apply_reviews.mark_pending", accept_arrives)
        _server_apply(data, record_id, "withdraw")
    _reverted(data, record_id)


@pytest.mark.parametrize(
    "reindex",
    [
        lambda data: send(data, [_hosted()], access_key()),
        rebuild_index,
    ],
    ids=["import", "rebuild"],
)
def test_a_decision_reverted_around_an_index_write_is_not_lost(withdrawn, reindex):
    data, record_id = withdrawn
    _server_apply(data, record_id, "withdraw")
    accept = _ledger(record_id, "withdraw", "accept")
    assert import_source_file(data, "review", accept)
    reindex(data)
    _reverted(data, record_id)


@pytest.mark.parametrize("damage", [b"{", b"[]", b'{"a": ["accept"]}', None])
def test_a_damaged_or_missing_applied_file_is_applied_again(withdrawn, damage):
    data, record_id = withdrawn
    _server_apply(data, record_id, "accept")
    saved = data / "reviewed.json"
    saved.unlink() if damage is None else saved.write_bytes(damage)
    send(data, [exported("conv", episode="ep-2")], access_key())
    maintain(data, threading.Lock(), words_only=True)
    assert _roles(data)[record_id] == "synthesis"
    assert json.loads(saved.read_bytes()) == {record_id: "accept"}


def test_trusted_records_stream_into_the_choice():
    pulled = []

    def records():
        for name in ("o", "p"):
            pulled.append(name)
            yield {"episode_id": name}

    def choose(group):
        seen = {}
        for record in group:
            assert len(pulled) == len(seen) + 1
            seen[record["episode_id"]] = record
        return seen

    # Only the first call, made before anything is pulled, is the trusted one.
    chosen = choose_reviewed_records(
        records(), {}, lambda group: choose(group) if not pulled else {}
    )
    assert len(chosen) == 2
