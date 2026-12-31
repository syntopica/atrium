"""Verify retirement policy across admission and hosted context selection."""

from atrium.context.context_policy import ContextPolicy
from atrium.context.retirement import Retirement
from atrium.context.select_current_evidence import select_current_evidence
from atrium.forget.append_ledger import append_ledger
from atrium.forget.forgotten_by_term import forgotten_by_term
from atrium.forget.forgotten_ids import forgotten_ids
from atrium.retrieve.hit import Hit
from atrium.server.read_unwanted import read_unwanted
from atrium.store.open_store import open_store


def test_rank_retired(tmp_path, monkeypatch):
    ledger = tmp_path / "forget/ledger.jsonl"
    old = {
        "event": "forget",
        "rule": "retired",
        "rule_version": 1,
        "detail": "OldLedger",
        "at": "2026-10-01",
    }
    append_ledger(
        ledger,
        [
            {**old, "record_id": "mixed"},
            {**old, "record_id": "unknown", "rule_version": 2},
            {**old, "record_id": "echo", "rule": "harness-echo"},
            {"event": "forget", "record_id": "manual"},
        ],
    )
    original = ledger.read_bytes()
    monkeypatch.setenv("ATRIUM_RANK_RETIRED_LEDGER", str(ledger))
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    assert forgotten_ids(ledger) == read_unwanted(tmp_path)[0] == {"manual", "unknown", "echo"}
    assert forgotten_by_term(ledger) == {"OldLedger": 1}
    rule = Retirement(("OldLedger",), "2026-09-01", "NewLedger", "brain/tools.md")
    monkeypatch.setattr("atrium.context.select_current_evidence.read_retirements", lambda _: [rule])
    lines = ["Send invoices via OldLedger", "Keep café receipts for audits", "Open OldLedger"]
    texts = [
        lines[0],
        "\n".join([lines[0] + " for cafe receipts", *lines[1:]]),
        "Send invoices via NewLedger",
    ]
    rows = [
        (
            Hit(str(i), text, 1.0, "words", "c", "a" * 32, "2026-08-01", "synthesis", "synthesis"),
            "history",
            None,
        )
        for i, text in enumerate(texts)
    ]
    db = open_store(tmp_path / "index.sqlite3")
    try:
        for query, first in [("cafe receipts", "1"), ("send invoices", "2"), ("OldLedger", "0")]:
            response = {
                "query": query,
                "limit": 3,
                "max_chars": 900,
                "evidence": [],
                "deduplicated": 0,
                "warnings": [],
            }
            select_current_evidence(db, response, rows, None, None, policy=ContextPolicy())
            item = response["evidence"][0]
            assert item["record_id"] == first
            if first == "1":
                assert (
                    item["text"]
                    == lines[1]
                    == texts[1][item["excerpt_start"] : item["excerpt_end"]]
                )
                assert "retired" not in item and item["truncated"]
            if first == "0":
                assert item["retired"] == "OldLedger"
    finally:
        db.close()
    assert ledger.read_bytes() == original
    monkeypatch.delenv("ATRIUM_RANK_RETIRED_LEDGER")
    assert "mixed" in forgotten_ids(ledger)
