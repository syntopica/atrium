"""The key check in front of the memory server, and search behind it."""

import json
import logging
import os
import stat
from dataclasses import replace

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from atrium.record import Record
from atrium.server.add_key import add_key
from atrium.server.build_app import build_app
from atrium.server.failed_attempts import FailedAttempts
from atrium.server.init_server import init_server
from atrium.server.key_digest import key_digest
from atrium.server.read_keys import read_keys
from atrium.server.revoke_key import revoke_key
from atrium.server.server_settings import ServerSettings
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation

SETTINGS = ServerSettings(
    server_id="0" * 32,
    url="https://memory.example.com",
    port=8765,
    socket=None,
    words_only=True,
)
MEMORIES = (
    "The blue kettle lives on the second shelf.",
    "The green ladder is in the invented garage.",
    "The yellow kite needs a new string.",
)
UNAUTHORIZED = {"error": "unauthorized"}


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))


@pytest.fixture
def data(tmp_path):
    init_server(tmp_path / "data", SETTINGS)
    return tmp_path / "data"


@pytest.fixture
def index(data):
    connection = open_store(data / "index.sqlite3")
    with connection:
        for number, text in enumerate(MEMORIES):
            record = Record(
                record_id=f"record-{number}",
                event_id="event-0",
                conversation_id=f"conversation-{number}",
                source_sha256="0" * 64,
                provider="invented",
                role="user",
                text=text,
                authored_at="2026-01-02T03:04:05+00:00",
                workspace=None,
                title=None,
                event_index=0,
            )
            write_conversation(connection, record.conversation_id, [record])
    connection.close()


@pytest.fixture
def reader(data):
    return add_key(data, "reader", frozenset({"read"}))


@pytest.fixture
def sync_only(data):
    return add_key(data, "pusher", frozenset({"sync"}))


@pytest.fixture
def client(data):
    with TestClient(build_app(data, SETTINGS), base_url=SETTINGS.url) as opened:
        yield opened


def _auth(key):
    return {"Authorization": f"Bearer {key}"}


def _rpc(client, key, method, params, headers=None):
    return client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        headers={
            "Accept": "application/json, text/event-stream",
            **_auth(key),
            **(headers or {}),
        },
    )


@pytest.fixture
def call(client, index):
    def run(tool, arguments, key):
        response = _rpc(client, key, "tools/call", {"name": tool, "arguments": arguments})
        assert response.status_code == 200
        result = response.json()["result"]
        text = "".join(part["text"] for part in result["content"])
        assert not result.get("isError"), text
        return text

    return run


def _error(client, key, arguments):
    response = _rpc(client, key, "tools/call", {"name": "search", "arguments": arguments})
    result = response.json()["result"]
    assert result["isError"]
    return result["content"][0]["text"]


@pytest.mark.parametrize(
    "header", [None, "Bearer wrong", "Basic abc", "Bearer ", "Bearer", b"Bearer \xff"]
)
@pytest.mark.parametrize("path", ["/mcp", "/sync/state", "/anything", "/mcp/"])
def test_no_valid_key_gets_401_and_nothing_else(client, header, path):
    headers = {} if header is None else {"Authorization": header}
    for method in ("GET", "POST", "PUT", "OPTIONS"):
        response = client.request(method, path, headers=headers, follow_redirects=False)
        assert response.status_code == 401
        assert response.json() == UNAUTHORIZED


def test_no_key_learns_nothing_from_host_origin_or_size(client):
    for headers in ({"Host": "evil.example.org"}, {"Origin": "https://evil.example.org"}):
        assert client.get("/sync/state", headers=headers).status_code == 401
    assert client.post("/mcp", content=b"x" * (4 * 1024 * 1024 + 1)).status_code == 401


def test_two_authorization_headers_are_refused(client, reader):
    headers = [("Authorization", f"Bearer {reader}"), ("Authorization", "Bearer wrong")]
    assert client.get("/anything", headers=headers).status_code == 401


def test_websocket_is_refused(client, reader):
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/mcp", headers=_auth(reader)),
    ):
        pass


def test_valid_key_finds_an_invented_memory(call, reader):
    assert "blue kettle" in call("search", {"query": "kettle"}, reader)


def test_the_modern_protocol_is_checked_too(client, index, sync_only):
    version = "2026-07-28"
    meta = {
        "io.modelcontextprotocol/protocolVersion": version,
        "io.modelcontextprotocol/clientInfo": {"name": "invented", "version": "1"},
        "io.modelcontextprotocol/clientCapabilities": {},
    }
    response = _rpc(
        client,
        sync_only,
        "tools/call",
        {"name": "search", "arguments": {"query": "kettle"}, "_meta": meta},
        {"MCP-Protocol-Version": version, "Mcp-Method": "tools/call", "Mcp-Name": "search"},
    )
    assert "needs the read permission" in response.text
    assert "blue kettle" not in response.text


def test_search_before_any_index_says_there_is_nothing_yet(client, data, reader):
    response = _rpc(client, reader, "tools/call", {"name": "search", "arguments": {"query": "x"}})
    result = response.json()["result"]
    assert not result.get("isError")
    assert "nothing to search yet" in result["content"][0]["text"]
    assert str(data) not in response.text
    assert not (data / "index.sqlite3").exists()


@pytest.mark.parametrize("limit", [0, 21])
def test_a_limit_outside_1_to_20_is_refused(client, reader, limit):
    assert "1 and 20" in _error(client, reader, {"query": "kettle", "limit": limit})


def test_a_broken_index_fails_without_details(client, data, reader):
    (data / "index.sqlite3").write_bytes(b"not a database at all" * 100)
    text = _error(client, reader, {"query": "zebra-question"})
    assert "search failed" in text
    assert str(data) not in text
    assert "zebra-question" not in text


def test_search_keeps_no_key_question_or_text_in_logs(call, data, reader, caplog, capsys):
    with caplog.at_level(logging.DEBUG, logger="atrium"):
        call("search", {"query": "kettle"}, reader)
    seen = caplog.text + "".join(capsys.readouterr())
    for secret in (reader, key_digest(reader), "blue kettle"):
        assert secret not in seen
    assert not (data.parent / "state").exists()


def test_revocation_applies_to_the_next_request_on_the_same_connection(client, data, reader):
    assert client.get("/anything", headers=_auth(reader)).status_code == 404
    revoke_key(data, "reader")
    assert client.get("/anything", headers=_auth(reader)).status_code == 401


def test_a_damaged_key_file_refuses_everyone(client, data, reader):
    assert client.get("/anything", headers=_auth(reader)).status_code == 404
    good = (data / "keys.jsonl").read_bytes()
    (data / "keys.jsonl").write_bytes(good + b"{damaged\n")
    for _ in range(2):
        response = client.get("/anything", headers=_auth(reader))
        assert (response.status_code, response.content) == (503, b"")
    (data / "keys.jsonl").write_bytes(good)
    assert client.get("/anything", headers=_auth(reader)).status_code == 404
    (data / "keys.jsonl").unlink()
    assert client.get("/anything", headers=_auth(reader)).status_code == 503


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads any file")
def test_a_key_file_that_can_no_longer_be_read_gives_503(client, data, reader):
    assert client.get("/anything", headers=_auth(reader)).status_code == 404
    (data / "keys.jsonl").chmod(0o000)
    try:
        assert client.get("/anything", headers=_auth(reader)).status_code == 503
    finally:
        (data / "keys.jsonl").chmod(0o600)


@pytest.mark.parametrize(
    ("url", "host", "status"),
    [
        ("https://memory.example.com", "memory.example.com:443", 200),
        ("https://memory.example.com", "Memory.Example.COM", 200),
        ("https://Memory.Example.com", "memory.example.com", 200),
        ("https://memory.example.com:443", "memory.example.com", 200),
        ("http://localhost", "localhost:80", 200),
        ("https://memory.example.com:8443", "MEMORY.example.com:8443", 200),
        ("https://memory.example.com", "memory.example.com:80", 421),
        ("https://memory.example.com", "memory.example.com:8443", 421),
        ("https://memory.example.com", "memory.example.com.evil.example.org", 421),
        ("https://memory.example.com:8443", "memory.example.com", 421),
        ("https://memory.example.com:8443", "memory.example.com:443", 421),
    ],
)
def test_the_host_ignores_case_and_the_default_port(data, url, host, status):
    headers = {**_auth(add_key(data, "all", frozenset({"read", "sync"}))), "Host": host}
    with TestClient(build_app(data, replace(SETTINGS, url=url)), base_url=url.lower()) as opened:
        assert opened.get("/sync/state", headers=headers).status_code == status
        # ``/mcp`` checks the Host a second time, inside the MCP library.
        listed = _rpc(opened, headers["Authorization"][7:], "tools/list", {}, {"Host": host})
        assert listed.status_code == status


def test_key_without_read_cannot_search(client, index, sync_only):
    assert "needs the read permission" in _error(client, sync_only, {"query": "kettle"})


def test_a_reader_cannot_open_sync(client, reader):
    for path in ("/sync", "/sync/state", "/sync/anything"):
        assert client.get(path, headers=_auth(reader)).status_code == 403


def test_sync_state_names_the_server_and_the_source(client, data, sync_only):
    assert client.get("/sync/state", headers=_auth(sync_only)).json() == {
        "server_id": SETTINGS.server_id,
        "source": False,
    }
    revoke_key(data, "source")
    source = add_key(data, "laptop", frozenset({"sync"}), source=True)
    assert client.get("/sync/state", headers=_auth(source)).json()["source"] is True


@pytest.mark.parametrize("path", ["/mcp", "/sync/state", "/anything"])
def test_foreign_host_and_origin_are_refused(client, data, path):
    key = add_key(data, "all", frozenset({"read", "sync"}))
    foreign_host = {**_auth(key), "Host": "evil.example.org"}
    foreign_origin = {**_auth(key), "Origin": "https://evil.example.org"}
    assert client.post(path, headers=foreign_host).status_code == 421
    assert client.post(path, headers=foreign_origin).status_code == 403


def test_the_configured_origin_is_accepted(client, sync_only):
    headers = {**_auth(sync_only), "Origin": SETTINGS.url}
    assert client.get("/sync/state", headers=headers).status_code == 200


@pytest.mark.parametrize("path", ["/mcp", "/sync/state", "/anything"])
def test_body_over_4_mib_is_refused(client, data, path):
    key = add_key(data, "all", frozenset({"read", "sync"}))
    body = b"x" * (4 * 1024 * 1024 + 1)
    assert client.post(path, content=body, headers=_auth(key)).status_code == 413
    chunks = iter([body[:1024], body[1024:]])
    assert client.post(path, content=chunks, headers=_auth(key)).status_code == 413


@pytest.mark.parametrize("method", ["GET", "DELETE", "PUT"])
def test_get_on_mcp_is_refused(client, reader, method):
    headers = {**_auth(reader), "Accept": "application/json, text/event-stream"}
    assert client.request(method, "/mcp", headers=headers).status_code == 405


def test_wrong_attempts_are_limited_and_a_valid_key_still_works(client, reader):
    for _ in range(60):
        assert client.get("/anything", headers=_auth("wrong")).status_code == 401
    limited = client.get("/anything", headers=_auth("wrong"))
    assert limited.status_code == 429
    assert limited.json() == {"error": "too many attempts"}
    assert client.get("/anything", headers=_auth(reader)).status_code == 404


def test_the_limit_window_passes_and_memory_stays_bounded(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr("time.monotonic", lambda: now[0])
    attempts = FailedAttempts()
    assert [attempts.limited() for _ in range(500)].count(False) == 60
    assert len(attempts.times) == 60
    now[0] += 61
    assert attempts.limited() is False


def _receipt(data, key):
    return data / "receipts" / f"{read_keys(data)[key_digest(key)].key_id}.json"


def test_the_last_use_is_recorded_at_most_once_a_minute(client, data, reader, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr("time.monotonic", lambda: now[0])
    receipt = _receipt(data, reader)
    receipt.parent.mkdir(mode=0o700)
    receipt.write_text(json.dumps({"other": 7, "last_use": "old"}))
    client.get("/anything", headers=_auth(reader))
    written = json.loads(receipt.read_text())
    assert written["other"] == 7
    assert written["last_use"].endswith("+00:00")
    assert stat.S_IMODE(receipt.stat().st_mode) == 0o600
    receipt.write_text(json.dumps({"last_use": "old"}))
    now[0] += 59
    client.get("/anything", headers=_auth(reader))
    assert json.loads(receipt.read_text())["last_use"] == "old"
    now[0] += 2
    client.get("/anything", headers=_auth(reader))
    assert json.loads(receipt.read_text())["last_use"] != "old"


@pytest.mark.parametrize("obstacle", ["folder", "damaged"])
def test_a_receipt_that_cannot_be_written_does_not_fail_the_request(client, data, reader, obstacle):
    if obstacle == "folder":
        (data / "receipts").write_text("in the way")
    else:
        _receipt(data, reader).parent.mkdir()
        _receipt(data, reader).write_text("{damaged")
    assert client.get("/anything", headers=_auth(reader)).status_code == 404
