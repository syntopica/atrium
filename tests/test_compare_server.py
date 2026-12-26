"""Private acceptance comparison using synthetic questions and a local test endpoint."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from benchmarks.acceptance.answered import answered
from benchmarks.acceptance.compare_server import main


@pytest.mark.parametrize(
    "evidence, expected",
    [
        ({"conversation_id": "abc"}, True),
        ({"conversation_id": "synthesis/abc"}, True),
        ({"conversation_id": "abcd"}, False),
        ({"note_path": "abc"}, True),
    ],
)
def test_answered_requires_the_whole_source_identity(evidence, expected):
    assert answered([evidence], "abc") is expected


def test_private_comparison_uses_equal_requests_and_ignores_partial(tmp_path, monkeypatch, capsys):
    requests = []

    class Endpoint(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append((self.path, data["params"]["arguments"]))
            answer = {"evidence": [{"conversation_id": "synthesis/alternate"}], "truncated": True}
            body = json.dumps({"result": {"structuredContent": answer}}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

    rows = tmp_path / "secret-path.jsonl"
    row = {
        "question": "private text",
        "answer_conversation_id": "correct",
        "partial": ["alternate"],
    }
    rows.write_text("\n".join(json.dumps(row) for _ in range(3)))
    monkeypatch.setenv("ATRIUM_SERVER_KEY", "synthetic")
    local = {
        "evidence": [{"conversation_id": "correct"}],
        "route": {"history_lane": "auto"},
        "steps": [{"pass": "rerank", "scored": 3, "applied": True}],
        "index_status": "ready",
    }
    monkeypatch.setattr(
        "benchmarks.acceptance.compare_server.local_context", lambda _: ("service", local)
    )
    with ThreadingHTTPServer(("127.0.0.1", 0), Endpoint) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            argv = [str(rows), f"http://127.0.0.1:{server.server_port}", "--parallel", "2"]
            assert main(argv) == 1
            reply = capsys.readouterr()
            assert not reply.err
            counts = json.loads(reply.out)
            assert counts["lost"] == 3 and counts["truncated"] == 3
            assert "private" not in reply.out and "correct" not in reply.out
            assert (
                requests
                == [("/mcp", {"query": "private text", "limit": 8, "max_chars": 16000})] * 4
            )
            rows.write_text(json.dumps({**row, "also_answers": ["alternate"]}))
            assert main(argv) == 0
            assert json.loads(capsys.readouterr().out)["lost"] == 0
            local["degraded"] = True
            assert main(argv) == 2
            reply = capsys.readouterr()
            assert "private" not in reply.err and "secret-path" not in reply.err
        finally:
            server.shutdown()
            thread.join(5)


def test_invalid_arguments_never_echo_a_path(capsys):
    assert main(["--secret-path"]) == 2
    assert "secret-path" not in capsys.readouterr().err


def test_nearest_rank_excludes_warmup_and_counts_errors():
    from benchmarks.acceptance.compare_answers import compare_answers

    def fake_local(_question):
        return "in_process", {
            "route": {"history_lane": "auto"},
            "index_status": "ready",
            "evidence": [],
            "steps": [{"pass": "rerank", "scored": 3, "applied": True}],
        }

    def fake_server(question):
        return int(question), {"evidence": [], "error": True}

    rows = [{"question": str(number), "answer_conversation_id": "id"} for number in range(1, 21)]
    result = compare_answers(rows, fake_local, fake_server, 1)
    assert (result["p50_seconds"], result["p95_seconds"]) == (10, 19)
    assert result["errors"] == 20
    assert result["in_process"] == 20


@pytest.mark.parametrize(
    "parallel, latency, code", [(1, 5, 0), (1, 5.01, 1), (2, 8, 0), (2, 8.01, 1)]
)
def test_latency_thresholds(tmp_path, monkeypatch, parallel, latency, code):
    rows = tmp_path / "set.jsonl"
    rows.write_text('{"question":"test","answer_conversation_id":"id"}')
    monkeypatch.setenv("ATRIUM_SERVER_KEY", "synthetic")
    result = {"lost": 2, "p95_seconds": latency, "questions": 10, "errors": 0}
    monkeypatch.setattr("benchmarks.acceptance.compare_server.compare_answers", lambda *_: result)
    assert main([str(rows), "https://memory.example.com", "--parallel", str(parallel)]) == code


def test_hosted_tool_contract_over_loopback(tmp_path, monkeypatch):
    from hosted_memory import seeded, session_key
    from sync_memory import Computer, Server

    from atrium.sync.connection import Connection
    from benchmarks.acceptance.remote_context import remote_context

    computer = Computer(tmp_path / "computer", monkeypatch)
    server = Server(tmp_path / "server")
    try:
        seeded(computer, server)
        key = session_key(server, permissions=("read",))
        elapsed, response = remote_context(Connection(server.url, key, {}), "kettle")
        assert elapsed > 0
        assert "error" not in response
        assert isinstance(response["evidence"], list)
    finally:
        server.stop()
