"""Private review compares exact identities against one admitted local index."""

import json
from contextlib import closing

import pytest

from atrium.erase.erased_conversations_file import erased_conversations_file
from atrium.feedback.review import review
from atrium.feedback.save_feedback import save_feedback
from atrium.record import Record
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation


@pytest.mark.parametrize("failure", [None, "missing", "erased", "corrupt"])
def test_feedback_snapshot(tmp_path, monkeypatch, capsys, failure):
    state = tmp_path / "PRIVATE"
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    index = state / "index.sqlite3"
    args = [str(tmp_path), "--stale", "--check-index"]
    if failure != "missing":
        with closing(open_store(index)) as db, db:
            for key, role in [("a", "user"), ("b", "source")]:
                record = Record(
                    key * 64, key, key, "c" * 32, "fixture", role, "PRIVATE", None, None, None, 0
                )
                write_conversation(db, key, [record])
    if failure == "erased":
        erased_conversations_file(state).write_text("a\n")
    if failure == "corrupt":
        index.write_text("PRIVATE")
    for key, revision in [("a", "c"), ("b", "d"), ("e", "c")]:
        save_feedback(
            tmp_path,
            {
                "schema_version": 1,
                "ts": "2026-12-31T12:00:00Z",
                "request_id": key * 32,
                "provenance": "agent",
                "rating": "outdated",
                "record_id": key * 64,
                "source_sha256": revision * 32,
                "rank": 1,
            },
        )
    if failure:
        assert review(args) == 1
        output = capsys.readouterr()
        assert not output.out and output.err == "Local index unavailable for revision checks\n"
        assert index.exists() == (failure != "missing")
        return
    decision = {
        "request_id": "a" * 32,
        "record_id": "a" * 64,
        "source_sha256": "c" * 32,
        "start": 0,
        "end": 1,
        "replacement_record_id": "b" * 64,
        "replacement_source_sha256": "c" * 32,
        "verified_by": "operator",
        "effective_date": "2026-01-01",
        "action": "replace",
    }
    ledger = tmp_path / "reviews.jsonl"
    ledger.write_text(json.dumps(decision) + "\n")
    assert review([*args, "--decisions", str(ledger), "--as-of", "2026-02-01"]) == 0
    output = capsys.readouterr()
    assert "PRIVATE" not in output.out and not output.err
    rows = [json.loads(line) for line in output.out.splitlines()]
    assert [row["local_revision"] for row in rows] == [
        {"status": "exact", "trust": "history"},
        {"status": "different"},
        {"status": "absent"},
    ]
    assert rows[0]["flags"][0]["corrections"] == [
        {**decision, "local_replacement": {"status": "exact", "trust": "untrusted"}}
    ]
    assert review([str(tmp_path), "--check-index"]) == 1
    assert not capsys.readouterr().out
