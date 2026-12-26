"""A changed alias or forget ledger reaches the index even with nothing queued."""

import json

import pytest
from load_test_sql import load_test_sql
from test_scribe_segment_contract import MATERIALIZED

from atrium.cli import main
from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.store.open_store import open_store


def _workspaces(index):
    connection = open_store(index, read_only=True)
    try:
        return sorted(row[0] for row in connection.execute(load_test_sql("policy/workspaces")))
    finally:
        connection.close()


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    (tmp_path / "state").mkdir()
    return tmp_path / "state"


def test_an_alias_change_makes_an_empty_slice_require_a_full_ingest(state, tmp_path, capsys):
    index = state / "index.sqlite3"
    empty = tmp_path / "empty-slice.jsonl"
    header = json.loads(MATERIALIZED.read_text(encoding="utf-8").splitlines()[0])
    empty.write_text(json.dumps(header | {"records": 0}) + "\n", encoding="utf-8")

    def ingest(path, *flags):
        return main(["--index", str(index), "ingest", *flags, str(path)])

    assert ingest(MATERIALIZED) == 0
    assert ingest(empty, "--partial") == 0
    old = _workspaces(index)[0]
    (state / "workspace-aliases.json").write_text(json.dumps({old: "p/renamed"}), encoding="utf-8")

    assert ingest(empty, "--partial") == 5
    assert ingest(MATERIALIZED) == 0
    assert "p/renamed" in _workspaces(index)
    capsys.readouterr()
    assert ingest(empty, "--partial") == 0
    assert ingest(MATERIALIZED) == 0
    assert "-> 0 records written" in capsys.readouterr().out


def test_a_forget_ledger_change_requires_a_full_ingest(state, tmp_path):
    index = state / "index.sqlite3"
    assert main(["--index", str(index), "ingest", str(MATERIALIZED)]) == 0
    append_ledger(forget_ledger_file(), [{"event": "forget", "record_id": "any"}])
    assert main(["--index", str(index), "ingest", "--partial", str(MATERIALIZED)]) == 5
    assert main(["--index", str(index), "ingest", str(MATERIALIZED)]) == 0
    assert main(["--index", str(index), "ingest", "--partial", str(MATERIALIZED)]) == 0
