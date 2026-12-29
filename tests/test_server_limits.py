import json
import socket
import threading
import time
from copy import copy
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from engine_server import EngineServer, filled, waited
from fake_models import install_fake_models

from atrium.server.add_key import add_key


@pytest.fixture
def reranker(monkeypatch):
    return install_fake_models(monkeypatch)


@pytest.fixture
def data(tmp_path, reranker):
    return filled(tmp_path / "data")


def post(server, path="/mcp", key=True, body=b"{}"):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {server.key}"
    try:
        with urlopen(Request(server.url + path, body, headers), timeout=30) as response:
            return response.status, dict(response.headers)
    except HTTPError as error:
        return error.code, dict(error.headers)


def asking(server, count):
    """Start ``count`` context calls; return the threads and their outcomes."""
    outcomes = []

    def one():
        outcomes.append(server.call("context", query="beta")[0])

    threads = [threading.Thread(target=one) for _ in range(count)]
    for thread in threads:
        thread.start()
    return threads, outcomes


def running(server):
    """The number of requests the limit counts now."""
    layer = server.app.middleware_stack
    while type(layer).__name__ != "RequestLimit":
        layer = layer.app
    return layer.running


def test_the_ninth_simultaneous_request_gets_busy(data, reranker):
    server = EngineServer(data)
    try:
        reranker.gate.clear()
        other = copy(server)
        other.key = add_key(data, "reader-two", frozenset({"read"}))
        threads, outcomes = asking(server, 4)
        others, more = asking(other, 4)
        waited(lambda: running(server) == 8)
        status, headers = post(server, "/sync/have")
        assert (status, headers["retry-after"]) == (503, "5")
        assert post(server, key=False)[0] == 401
        reranker.gate.set()
        for thread in threads + others:
            thread.join(20)
        assert outcomes + more == [False] * 8
        waited(lambda: running(server) == 0)
    finally:
        reranker.gate.set()
        server.stop()


def test_a_client_that_leaves_keeps_its_slot_until_the_work_ends(data, reranker):
    server = EngineServer(data, max_requests=1)
    try:
        reranker.gate.clear()
        call = {"name": "context", "arguments": {"query": "beta"}}
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": call})
        leaving = socket.create_connection(("127.0.0.1", server.port))
        leaving.sendall(
            f"POST /mcp HTTP/1.1\r\nHost: 127.0.0.1:{server.port}\r\n"
            f"Authorization: Bearer {server.key}\r\nContent-Type: application/json\r\n"
            "Accept: application/json, text/event-stream\r\n"
            f"Content-Length: {len(body)}\r\n\r\n{body}".encode()
        )
        waited(lambda: reranker.inside == 1)
        leaving.close()
        time.sleep(0.2)
        assert post(server)[0] == 503
        reranker.gate.set()
        waited(lambda: running(server) == 0)
        assert not server.call("context", query="beta")[0]
    finally:
        reranker.gate.set()
        server.stop()


def test_a_failing_request_gives_its_slot_back(data):
    server = EngineServer(data, max_requests=1)
    try:
        assert post(server, "/sync/have", body=b"not json")[0] >= 400
        assert server.call("context", query="")[0]
        waited(lambda: running(server) == 0)
    finally:
        server.stop()


@pytest.mark.parametrize("path", ["/mcp", "/sync/have"])
def test_a_body_that_does_not_arrive_in_time_gets_408_and_frees_the_slot(data, path):
    server = EngineServer(data, body_seconds=0.3, max_requests=1)
    try:
        slow = socket.create_connection(("127.0.0.1", server.port), timeout=10)
        slow.sendall(
            f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{server.port}\r\n"
            f"Authorization: Bearer {server.key}\r\nContent-Type: application/json\r\n"
            "Content-Length: 100\r\n\r\n{".encode()
        )
        assert slow.recv(100).startswith(b"HTTP/1.1 408")
        slow.close()
        waited(lambda: running(server) == 0)
        log = next(server.data.glob("access-*.jsonl")).read_text()
        assert json.loads(log.splitlines()[-1])["status"] == 408
    finally:
        server.stop()


def test_the_answer_itself_is_not_timed(data, reranker):
    server = EngineServer(data, body_seconds=2.0)
    try:
        reranker.gate.clear()

        def answer_late():
            # Only once the body is in: the answer then outlasts the body's time.
            waited(lambda: reranker.inside == 1)
            time.sleep(2.5)
            reranker.gate.set()

        threading.Thread(target=answer_late, daemon=True).start()
        assert not server.call("context", query="beta")[0]
    finally:
        server.stop()
