import json
import stat
import time
from datetime import UTC, datetime

import pytest
from engine_server import EngineServer, filled
from fake_models import install_fake_models
from test_server_limits import post

from atrium.server.add_key import add_key

QUERY = "sentinelquestion beta"
TEXT = "sentineltext lives here"


@pytest.fixture
def server(tmp_path, monkeypatch):
    install_fake_models(monkeypatch)
    opened = EngineServer(filled(tmp_path / "data"))
    yield opened
    opened.stop()


def log_file(server):
    return server.data / f"access-{datetime.now(UTC):%Y-%m}.jsonl"


def lines(server):
    return [json.loads(line) for line in log_file(server).read_text().splitlines()]


def test_the_log_has_no_key_question_or_text(server):
    saved = server.call("remember", project="demo", title="Sentinel", summary=TEXT)[2]
    found = server.call("context", query=QUERY)[2]
    server.call("search", query=QUERY, project="demo")
    server.call("recall", project="demo")
    written = log_file(server).read_text()
    for secret in (server.key, "sentinel", "lives here", "demo"):
        assert secret not in written.lower()
    by_operation = {line["operation"]: line for line in lines(server)}
    assert by_operation["remember"]["record_ids"] == [saved["record_id"]]
    assert by_operation["context"]["record_ids"] == [i["record_id"] for i in found["evidence"]]
    assert by_operation["search"]["record_ids"]
    assert by_operation["recall"]["record_ids"]
    line = by_operation["context"]
    assert line["key"].startswith("reader-")
    assert line["status"] == 200
    assert line["bytes"] > 0
    assert line["milliseconds"] >= 0
    assert line["at"].endswith("Z")
    assert stat.S_IMODE(log_file(server).stat().st_mode) == 0o600


def test_refusals_failures_and_unknown_names_are_logged(server, monkeypatch):
    server.call("context", query="")
    server.call("search", query="x", limit="many")
    server.call("sentinel_tool")
    post(server, "/sentinel/path")
    post(server, "/sync/files/sentinelname")
    post(server, "/sync/state", key=False)

    def broken(*args, **kwargs):
        raise RuntimeError("sentinel")

    monkeypatch.setattr("atrium.server.tools.hosted_recall.recent_episodes", broken)
    assert server.call("recall", project="demo")[0]
    assert [(line["operation"], line["status"]) for line in lines(server)] == [
        ("context", 400),
        ("search", 400),
        ("other", 400),
        ("other", 404),
        ("/sync/files/{name}", 405),
        ("recall", 500),
    ]
    assert "sentinel" not in log_file(server).read_text()


def test_a_busy_and_a_forbidden_request_are_logged(server):
    layer = server.app.middleware_stack
    while type(layer).__name__ != "RequestLimit":
        layer = layer.app
    layer.running = 8
    assert post(server, "/sync/have")[0] == 503
    layer.running = 0
    server.key = add_key(server.data, "memory", frozenset({"remember"}))
    assert post(server, "/sync/have")[0] == 403
    # The client has the whole body before the server ends the answer and logs it.
    deadline = time.monotonic() + 10
    while len(lines(server)) < 2 and time.monotonic() < deadline:
        time.sleep(0.01)
    assert [(line["operation"], line["status"]) for line in lines(server)[-2:]] == [
        ("/sync/have", 503),
        ("/sync/have", 403),
    ]


def test_a_log_that_cannot_be_written_fails_no_request(server):
    log_file(server).mkdir()
    assert not server.call("context", query="beta")[0]
