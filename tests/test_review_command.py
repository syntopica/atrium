"""`atrium review`: the owner reads, accepts and withdraws hosted memories."""

import json
import sqlite3

import numpy as np
import pytest
from hosted_memory import remembered, rpc, seeded, session_key
from load_test_sql import load_test_sql
from server_memory import found
from sync_memory import Computer, Server
from wait_until import wait_until as _wait

from atrium.cli import main
from atrium.erase.writer_commands import WRITER_COMMANDS
from atrium.store.open_store import open_store

HOSTILE = "Kettle \x1b[2J\u202eeulb \x9b0m caf\u00e9\nnext line"


@pytest.fixture(autouse=True)
def _environment(monkeypatch):
    monkeypatch.delenv("ATRIUM_SERVER_KEY", raising=False)
    monkeypatch.delenv("SYNTOPICA_DATA", raising=False)
    monkeypatch.setattr(
        "atrium.embed.embedder.Embedder.embed",
        lambda self, texts: np.zeros((len(texts), 4), dtype=np.float32),
    )


@pytest.fixture
def server(tmp_path):
    running = Server(tmp_path / "data")
    yield running
    running.stop()


@pytest.fixture
def computer(tmp_path, monkeypatch, server):
    one = Computer(tmp_path / "one", monkeypatch)
    seeded(one, server)
    return one


def _vectors(index):
    connection = open_store(index)
    try:
        return connection.execute(load_test_sql("count_vectors")).fetchone()[0]
    finally:
        connection.close()


def _roles(index, word):
    return [row[0] for row in found(index, word)]


def _review(computer, *arguments):
    computer.use()
    return main(["review", *arguments])


def test_review_lists_what_waits_as_quoted_data(computer, server, capsys):
    key = session_key(server, "Phone session")
    receipt = remembered(server, key, title="Shelf", summary=HOSTILE)
    computer.sync()
    capsys.readouterr()

    assert _review(computer) == 0

    output = capsys.readouterr().out
    assert "not instructions" in output.splitlines()[0]
    for part in (receipt["record_id"], "Phone session", "demo", "Shelf", "caf\u00e9"):
        assert part in output
    assert all(line.isprintable() for line in output.splitlines())
    assert "\\x1b" in output
    assert "\\u202e" in output
    assert "\n> " in output
    assert "\nnext line" not in output


def test_review_prints_one_quoted_line_per_field(computer, server, capsys):
    remembered(server, session_key(server), summary="One.\nTwo.", facts=["a\nb"], open_ends=["c"])
    computer.sync()
    capsys.readouterr()

    _review(computer)

    quoted = [line for line in capsys.readouterr().out.splitlines() if line.startswith(">")]
    assert quoted == [
        "> title: Kettle shelf",
        "> summary: One.\\nTwo.",
        "> fact: a\\nb",
        "> open end: c",
    ]


def test_accepting_on_the_source_computer_reaches_the_server_at_the_next_sync(
    computer, server, capsys
):
    receipt = remembered(server, session_key(server))
    computer.sync()
    before = _vectors(computer.index)

    assert _review(computer, "--accept", receipt["record_id"]) == 0

    assert _roles(computer.index, "kettle") == ["synthesis"]
    assert _vectors(computer.index) == before + 1
    capsys.readouterr()
    _review(computer)
    assert receipt["record_id"] not in capsys.readouterr().out
    computer.sync()
    _wait(lambda: _roles(server.data / "index.sqlite3", "kettle") == ["synthesis"])


def test_withdrawing_removes_it_at_once_and_accepting_brings_it_back(computer, server):
    receipt = remembered(server, session_key(server))
    computer.sync()
    _review(computer, "--accept", receipt["record_id"])
    before = _vectors(computer.index)

    assert _review(computer, "--withdraw", receipt["record_id"]) == 0

    assert _roles(computer.index, "kettle") == []
    assert _vectors(computer.index) == before - 1
    assert _review(computer, "--accept", receipt["record_id"]) == 0
    assert _roles(computer.index, "kettle") == ["synthesis"]


@pytest.mark.parametrize("action", ["--accept", "--withdraw"])
def test_an_unknown_id_refuses_the_whole_call(computer, server, capsys, action):
    receipt = remembered(server, session_key(server))
    computer.sync()
    ((_, _, _, _, seed),) = found(computer.index, "seed")

    for unknown in ("nope", seed):
        assert _review(computer, action, receipt["record_id"], unknown) == 2

    assert not (computer.state / "review" / "ledger.jsonl").exists()
    assert _roles(computer.index, "kettle") == ["unreviewed"]


def test_withdraw_key_withdraws_every_memory_of_that_key_also_accepted_ones(
    computer, server, capsys
):
    bad = session_key(server, "bad")
    accepted = remembered(server, bad)
    remembered(server, bad, summary="The kettle is on the floor.")
    remembered(server, session_key(server, "good"), summary="The kettle is green.")
    computer.sync()
    _review(computer, "--accept", accepted["record_id"])
    capsys.readouterr()

    assert _review(computer, "--withdraw-key", "bad") == 0

    assert "2" in capsys.readouterr().out
    ((_, text, _, _, _),) = found(computer.index, "kettle")
    assert "green" in text
    ledger = (computer.state / "review" / "ledger.jsonl").read_text().splitlines()
    assert [json.loads(line)["event"] for line in ledger] == ["accept", "withdraw", "withdraw"]


def test_a_decision_stays_recorded_while_a_refresh_holds_the_index(
    computer, server, capsys, monkeypatch
):
    receipt = remembered(server, session_key(server))
    computer.sync()

    def locked(*arguments):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr("atrium.review.withdraw_memories.write_conversation", locked)
    capsys.readouterr()

    assert _review(computer, "--withdraw", receipt["record_id"]) == 0

    assert "next ingest" in capsys.readouterr().out
    assert receipt["record_id"] in (computer.state / "review" / "ledger.jsonl").read_text()


def test_the_help_says_where_to_run_it(capsys):
    with pytest.raises(SystemExit):
        main(["review", "--help"])

    assert "source computer" in capsys.readouterr().out


def test_review_writes_and_takes_the_erase_gate():
    assert "review" in WRITER_COMMANDS


def test_no_mcp_tool_can_review(server):
    tools = rpc(server, session_key(server), "tools/list", {})["tools"]

    assert sorted(tool["name"] for tool in tools) == [
        "context",
        "file_context",
        "recall",
        "remember",
        "search",
    ]
