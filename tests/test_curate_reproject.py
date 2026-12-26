"""Recompute the derived project field without calling extraction again."""

import json

from atrium.cli import main
from atrium.record import Record
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation


def test_reproject_previews_then_rewrites_only_resolvable_claims(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    directory = tmp_path / "curation"
    directory.mkdir()
    ledger = directory / "claims.jsonl"
    rows = [{"candidate_id": key, "project": "branch", "text": "unchanged"} for key in "ab"]
    ledger.write_text("".join(json.dumps(row) + "\n" for row in rows))
    original = ledger.read_bytes()
    (directory / "candidates.jsonl").write_text(
        json.dumps({"candidate_id": "a", "sources": [{"conversation_id": "source"}]}) + "\n"
    )
    connection = open_store(tmp_path / "index.sqlite3")
    record = Record(
        record_id="one",
        event_id="e",
        conversation_id="source",
        provider="test",
        role="user",
        workspace="[HOME]/p/demo.worktrees/branch",
        text="text",
        source_sha256="0" * 64,
        event_index=0,
        authored_at=None,
        title=None,
    )
    with connection:
        write_conversation(connection, "source", [record])
    connection.close()
    assert main(["curate-reproject"]) == 0
    assert "1 unresolved" in capsys.readouterr().out
    assert ledger.read_bytes() == original
    assert main(["curate-reproject", "--apply"]) == 0
    rows[0]["project"] = "demo"
    assert [json.loads(line) for line in ledger.read_text().splitlines()] == rows
    changed = ledger.stat().st_mtime_ns
    assert main(["curate-reproject", "--apply"]) == 0
    assert ledger.stat().st_mtime_ns == changed


def test_reproject_refuses_missing_sources_or_a_broken_ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    assert main(["curate-reproject", "--apply"]) == 1
    directory = tmp_path / "curation"
    directory.mkdir(exist_ok=True)
    (directory / "candidates.jsonl").write_text("")
    claims = directory / "claims.jsonl"
    claims.write_text('{"unfinished":')
    open_store(tmp_path / "index.sqlite3").close()
    assert main(["curate-reproject", "--apply"]) == 1
    assert claims.read_text() == '{"unfinished":'
