"""Search behind the key check of the memory server."""

import logging

import pytest
from gate_client_fixture import gate_client_fixture  # noqa: F401
from gate_data_fixture import gate_data_fixture  # noqa: F401
from gate_reader_fixture import gate_reader_fixture  # noqa: F401
from gate_state_fixture import gate_state_fixture  # noqa: F401
from gate_sync_only_fixture import gate_sync_only_fixture  # noqa: F401
from mcp_rpc import mcp_rpc as _rpc

from atrium.record import Record
from atrium.server.key_digest import key_digest
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation

MEMORIES = (
    "The blue kettle lives on the second shelf.",
    "The green ladder is in the invented garage.",
    "The yellow kite needs a new string.",
)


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


def test_key_without_read_cannot_search(client, index, sync_only):
    assert "needs the read permission" in _error(client, sync_only, {"query": "kettle"})
