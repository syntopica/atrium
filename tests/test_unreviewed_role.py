"""A memory a hosted session saved stays out of automatic answers until accepted."""

import json
import threading

import numpy as np
import pytest
from initialize_server_data import initialize_server_data
from load_test_sql import load_test_sql
from server_memory import access_key, exported, marks, rows, send

from atrium.cli import main
from atrium.context.dense_hits import dense_hits
from atrium.context.dense_matrix import DenseMatrix
from atrium.context.dense_matrix_scope import dense_matrix_scope
from atrium.context.ensure_context_indexes import ensure_context_indexes
from atrium.context.render_hit import render_hit
from atrium.context.retirement import Retirement
from atrium.context.retrieve_context import retrieve_context
from atrium.curate.screen_registry import screen_registry
from atrium.forget.retired_candidates import retired_candidates
from atrium.ingest.record_identity import record_identity
from atrium.ingest.to_synthesis_records import to_synthesis_records
from atrium.recall.file_episodes import file_episodes
from atrium.recall.recent_episodes import recent_episodes
from atrium.remember.build_remembered_record import build_remembered_record
from atrium.remember.index_remembered_record import index_remembered_record
from atrium.remember.remembered_conversation_id import remembered_conversation_id
from atrium.retrieve.search import search
from atrium.server.import_source_file import import_source_file
from atrium.server.maintain import maintain
from atrium.server.rebuild_index import rebuild_index
from atrium.store.open_store import open_store
from atrium.synthesize.population_report import population_report
from atrium.synthesize.write_record import write_record

pytestmark = pytest.mark.usefixtures("unverified_writers")

WORKSPACE = "[HOME]/p/proj"
WRITER = {"key": "hosted-key", "name": "cloud"}
STATEMENT = {
    "title": "Deploy port",
    "summary": "zanzibar listens on 9000, set in cache.py",
    "facts": ["zanzibar listens on port 9000 in every environment"],
    "open_ends": [],
}


def _record(name, *, writer=WRITER, supersedes=(), episode=None, model="remember", summary=None):
    record = {
        "job_key": (name * 32)[:32],
        "conversation_id": (name * 64)[:64],
        "episode_id": episode or (name * 24)[:24],
        "event_ids": [],
        "model_requested": model,
        "authored_at": "2026-10-01T00:00:00Z",
        "workspace": WORKSPACE,
        "supersedes": list(supersedes),
        "output": {**STATEMENT, "summary": summary or STATEMENT["summary"]},
    }
    if writer is not None:
        record["writer"] = writer
    return record


def _id(record):
    return record_identity(f"synthesis/{record['conversation_id']}", record["episode_id"])


def _ledger(*decisions):
    return "".join(
        json.dumps({"record_id": record_id, "event": event}) + "\n"
        for record_id, event in decisions
    ).encode()


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    return tmp_path / "state"


def _write(state, *records):
    for record in records:
        write_record(state / "synthesis", record["job_key"], record)
    (state / "synthesis" / "active-recipe.json").write_text(json.dumps({"model_priority": []}))


def _decide(state, *decisions):
    ledger = state / "review" / "ledger.jsonl"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_bytes(_ledger(*decisions))


def _ingest():
    assert main(["ingest-synthesis"]) == 0


def _roles(index):
    return {row[4]: row[0] for row in rows(index)}


@pytest.fixture
def index(state):
    _write(state, _record("h"))
    _ingest()
    connection = open_store(state / "index.sqlite3")
    ensure_context_indexes(connection)
    connection.commit()
    yield connection
    connection.close()


def test_a_record_with_a_writer_is_unreviewed_when_nobody_passes_the_ledger():
    (hosted,) = to_synthesis_records(_record("h"), WORKSPACE)
    (own,) = to_synthesis_records(_record("o", writer=None), WORKSPACE)
    assert (hosted.role, own.role) == ("unreviewed", "synthesis")
    assert list(to_synthesis_records(_record("h"), WORKSPACE, {hosted.record_id: "withdraw"})) == []


def test_search_finds_it_and_labels_it(index, state, capsys):
    (hit,) = search(index, "zanzibar", 5, "words")
    assert render_hit(hit)["trust"] == "unreviewed"
    capsys.readouterr()
    assert main(["search", "zanzibar", "--words"]) == 0
    assert "unreviewed" in capsys.readouterr().out


def _context_words(connection):
    response = retrieve_context(connection, "zanzibar port", lane="words")
    assert response["index_status"] == "ready"
    return response["evidence"]


def _context_dense(connection):
    (record_id,) = connection.execute(load_test_sql("remember/first_record_id")).fetchone()
    vector = np.ones(384, dtype=np.float32) / np.sqrt(384)
    connection.execute(load_test_sql("insert_vector"), (record_id, vector.tobytes()))
    matrix = DenseMatrix(
        0, np.array([record_id]), np.array(["unreviewed"]), np.array([WORKSPACE]), vector[None]
    )
    assert not dense_matrix_scope(matrix, curated=False, workspace=None).any()
    return dense_hits(connection, vector, 5, curated=False)


@pytest.mark.parametrize(
    "surface",
    [
        _context_words,
        _context_dense,
        lambda connection: recent_episodes(connection, WORKSPACE, 5),
        lambda connection: file_episodes(connection, WORKSPACE, '"cache.py"', 5),
    ],
    ids=["context words", "context dense", "recall", "file-context"],
)
def test_no_automatic_surface_returns_it(surface, index):
    assert list(surface(index)) == []


def test_it_gets_no_vector_until_accepted(state):
    embedded = []

    class _Unit:
        def embed(self, texts):
            embedded.extend(texts)
            return np.ones((len(texts), 384), dtype=np.float32) / np.sqrt(384)

    connection = open_store(state / "index.sqlite3")
    try:
        record = _record("h")
        index_remembered_record(connection, record, _Unit())
        assert not embedded
        index_remembered_record(connection, record, _Unit(), {_id(record): "accept"})
        assert embedded
    finally:
        connection.close()


def test_accepting_changes_the_role_in_the_next_ingest(state):
    record = _record("h")
    _write(state, record)
    _ingest()
    assert _roles(state / "index.sqlite3") == {_id(record): "unreviewed"}
    _decide(state, (_id(record), "accept"))
    _ingest()
    assert _roles(state / "index.sqlite3") == {_id(record): "synthesis"}


def test_withdrawing_removes_it_from_the_index_and_keeps_the_file(state):
    record = _record("h")
    _write(state, record)
    _ingest()
    _decide(state, (_id(record), "accept"), (_id(record), "withdraw"))
    _ingest()
    assert rows(state / "index.sqlite3") == []
    assert (state / "synthesis" / "records" / f"{record['job_key']}.json").exists()


@pytest.mark.parametrize(
    ("decisions", "declared"), [([], False), (["accept"], True), (["withdraw"], False)]
)
def test_it_supersedes_only_when_accepted(state, decisions, declared):
    trusted = _record("o", writer=None, summary="the port is 80")
    hosted = _record("h", supersedes=[_id(trusted)])
    _write(state, trusted, hosted)
    _decide(state, *((_id(hosted), decision) for decision in decisions))
    _ingest()
    assert bool(marks(state / "index.sqlite3")) is declared


def test_remembering_it_declares_no_supersession(state):
    connection = open_store(state / "index.sqlite3")
    try:
        index_remembered_record(connection, _record("h", supersedes=["f" * 64]), None)
    finally:
        connection.close()
    assert marks(state / "index.sqlite3") == []


def test_it_never_displaces_a_trusted_record_of_the_same_episode(state):
    trusted = _record("o", writer=None, episode="shared", model="low")
    hosted = _record("h", episode="shared", model="high")
    _write(state, trusted, hosted)
    (state / "synthesis" / "active-recipe.json").write_text(
        json.dumps({"model_priority": ["high", "low"]})
    )
    _ingest()
    assert _roles(state / "index.sqlite3") == {_id(trusted): "synthesis"}


def test_a_withdrawn_record_leaves_its_episode_to_the_others(state):
    hosted = _record("h", episode="shared", model="high")
    other = _record("o", episode="shared", model="low")
    _write(state, hosted, other)
    (state / "synthesis" / "active-recipe.json").write_text(
        json.dumps({"model_priority": ["high", "low"]})
    )
    _decide(state, (_id(hosted), "withdraw"))
    _ingest()
    assert _roles(state / "index.sqlite3") == {_id(other): "unreviewed"}
    report = population_report(state / "synthesis", set(), reviews={_id(hosted): "withdraw"})
    assert {row["model"]: row["intended"] for row in report} == {"high": 0, "low": 1}


def test_curation_skips_it_until_accepted(state):
    record = _record("h")
    _write(state, record)
    assert screen_registry(state / "synthesis").candidates == ()
    _decide(state, (_id(record), "accept"))
    assert screen_registry(state / "synthesis").candidates


def test_forgetting_by_name_finds_it(index):
    found = retired_candidates(index, [Retirement(("zanzibar",), "2027-01-01", "x", "note")])
    assert [role for _, role in found.values()] == ["unreviewed"]


def test_ids_of_existing_remembered_records_do_not_change():
    args = ("[HOME]/p/proj", '{"claim":"the demo uses port 8080"}', ["abc"])
    fixed = "87e5400b47b0417e834da7503d2e68594883b3346d712c96ddd2f71bf36ff190"
    assert remembered_conversation_id(*args) == fixed
    assert remembered_conversation_id(*args, None) == fixed
    assert remembered_conversation_id(*args, "hosted-key") != fixed
    own = build_remembered_record(STATEMENT, WORKSPACE, [], "2026-10-01T00:00:00Z", writer=None)
    hosted = build_remembered_record(
        STATEMENT, WORKSPACE, [], "2026-10-01T00:00:00Z", writer=WRITER
    )
    assert "writer" not in own
    assert hosted["writer"] == WRITER
    assert hosted["conversation_id"] != own["conversation_id"]
    assert hosted["job_key"] != own["job_key"]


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
