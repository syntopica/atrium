"""Correlated, content-free timing survives a client that stops waiting."""

import json
import socket
import time

from context_corpus import corpus as corpus  # noqa: PLC0414 -- pytest fixture
from test_context_service import _request
from test_context_service import served as served  # noqa: PLC0414 -- pytest fixture

from atrium.context.context_hits import context_hits
from atrium.context.run_context_cli import run_context_cli
from atrium.serve.request_context_service import request_context_service


def _events(state):
    return [
        json.loads(line)
        for path in (state / "context-steps").glob("*.jsonl")
        for line in path.read_text().splitlines()
    ]


def test_timeout_keeps_the_stalled_pass_and_skips_later_passes(served, monkeypatch, capsys):
    _, project, state, index, path, _ = served
    called = []

    def slow(*args, **kwargs):
        called.append(kwargs["curated"])
        # Outlive the client's deadline, however long it took to get here.
        time.sleep(max(0.0, kwargs["deadline"] - time.monotonic()) + 0.2)
        return context_hits(*args, **kwargs)

    monkeypatch.setattr("atrium.context.retrieve_context.context_hits", slow)
    monkeypatch.setattr("atrium.context.run_context_cli.context_socket_path", lambda _: path)
    monkeypatch.setattr("atrium.context.run_context_cli._SERVICE_TIMEOUT_S", 2.0)
    assert run_context_cli(index, "Server-a sentinel", project, 4, 1500, "words", state) == 1
    answer = json.loads(capsys.readouterr().out)
    assert answer["served_by"] == "service_timeout"
    (query_log,) = (state / "synthesis" / "queries").glob("*.jsonl")
    logged = json.loads(query_log.read_text())
    deadline = time.monotonic() + 10
    while len(_events(state)) < 2 and time.monotonic() < deadline:
        time.sleep(0.01)
    start, end = _events(state)
    assert start["rid"] == end["rid"] == logged["request_id"] == answer["request_id"]
    assert end["over_deadline_ms"] > 0
    assert end["outcome"] == "reply_dropped"
    assert end["steps"][0]["pass"] == "curated"
    assert end["steps"][0]["ms"] >= 150
    assert called == [True]
    assert "sentinel" not in json.dumps([start, end])
    assert logged["elapsed_ms"] >= 1600 and logged["steps"] == []


def test_malformed_or_foreign_state_cannot_direct_service_writes(served, tmp_path):
    _, project, state, index, path, _ = served
    request = _request(index, project, state)
    for foreign in [None, str(tmp_path / "foreign")]:
        request["state"] = foreign
        request_context_service(path, request, timeout=2)
    for payload in [b"null\n", b"[1]\n", b"?\n"]:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
            peer.settimeout(2)
            peer.connect(str(path))
            peer.sendall(payload)
            assert "error" in json.loads(peer.recv(1024))
    assert not (tmp_path / "foreign").exists()
    assert not _events(state)


def test_completed_requests_log_compact_steps_and_correlation(served, monkeypatch, capsys):
    _, project, state, index, path, _ = served
    monkeypatch.setattr("atrium.context.run_context_cli.context_socket_path", lambda _: path)
    assert run_context_cli(index, "Server-a", project, 4, 1500, "words", state) == 0
    answer = json.loads(capsys.readouterr().out)
    (log,) = (state / "synthesis" / "queries").glob("*.jsonl")
    event = json.loads(log.read_text())
    assert event["request_id"] == answer["request_id"]
    assert [s["pass"] for s in event["steps"]] == ["history", "curated", "links"]
    assert all(set(s) <= {"pass", "ms", "candidates", "scored"} for s in event["steps"])


def test_expired_request_skips_store_access(served, monkeypatch):
    _, project, state, index, path, _ = served
    request = _request(index, project, state)
    request["timeout_s"] = -1

    def forbidden(*args):
        raise AssertionError("expired request opened store")

    monkeypatch.setattr("atrium.serve.serve_context_request.live_dense_generation", forbidden)
    answer = request_context_service(path, request, timeout=2)
    assert "context_service_timeout" in answer["warnings"]
    assert answer["steps"] == []


def test_trace_stays_beside_index_link_and_prunes_only_old_daily_logs(tmp_path):
    from atrium.telemetry.context_journal import ContextJournal

    state = tmp_path / "private"
    cache = tmp_path / "cache"
    cache.mkdir()
    folder = state / "context-steps"
    folder.mkdir(mode=0o700, parents=True)
    for day in range(1, 15):
        (folder / f"2000-01-{day:02d}.jsonl").touch()
    other = folder / "other.jsonl"
    other.touch()
    index = state / "index.sqlite3"
    index.symlink_to(cache / "index")
    journal = ContextJournal(
        {"state": str(state), "index": str(index), "request_id": "unsafe"}, state, index
    )
    journal.end({}, "replied")
    assert not (cache / "context-steps").exists()
    assert not (folder / "2000-01-01.jsonl").exists()
    assert other.exists()
    start, end = _events(state)
    assert start["rid"] == end["rid"] != "unsafe"
    assert (folder / (start["ts"][:10] + ".jsonl")).stat().st_mode & 0o777 == 0o600


def test_trace_rejects_symlink_and_stops_at_daily_limit(tmp_path):
    from datetime import UTC, datetime

    from atrium.telemetry.append_journal_line import append_journal_line

    folder = tmp_path / "context-steps"
    folder.mkdir(mode=0o700)
    target = tmp_path / "untouched"
    target.touch(mode=0o600)
    log = folder / f"{datetime.now(UTC).date()}.jsonl"
    log.symlink_to(target)
    append_journal_line(tmp_path, {"kind": "start"})
    assert target.stat().st_size == 0
    log.unlink()
    log.touch(mode=0o600)
    with log.open("wb") as stream:
        stream.truncate(16 * 1024 * 1024)
    append_journal_line(tmp_path, {"kind": "start"})
    assert log.stat().st_size == 16 * 1024 * 1024
