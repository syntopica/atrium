"""Check retirement ordering and metadata for a record about two tools."""

import pytest

from atrium.context.context_policy import ContextPolicy
from atrium.context.retirement import Retirement
from atrium.context.select_current_evidence import select_current_evidence
from atrium.retrieve.hit import Hit
from atrium.store.open_store import open_store


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    ("query", "date", "first"),
    [("billing", "2026-06-01", "current"), ("legacy billing", "2026-01-01", "mixed")],
)
def test_multiple_retirements(tmp_path, monkeypatch, reverse, query, date, first):
    rules = [
        Retirement(("OldMail",), "2026-03-01", "Mail", "brain/mail.md"),
        Retirement(("OldPay", "Legacy"), "2026-09-01", "Pay", "brain/pay.md"),
    ]
    if reverse:
        rules.reverse()
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    monkeypatch.setattr("atrium.context.select_current_evidence.read_retirements", lambda _: rules)
    candidates = [
        (Hit(key, text, 1.0, "words", "c", "a" * 32, date, "p", "assistant"), "history", None)
        for key, text in [("mixed", "OldMail and OldPay billing"), ("current", "Pay billing")]
    ]
    response = {
        "query": query,
        "limit": 2,
        "max_chars": 900,
        "evidence": [],
        "deduplicated": 0,
        "warnings": [],
    }
    db = open_store(tmp_path / "index.sqlite3")
    try:
        select_current_evidence(db, response, candidates, None, None, policy=ContextPolicy())
    finally:
        db.close()
    assert response["evidence"][0]["record_id"] == first
    items = {item["record_id"]: item for item in response["evidence"]}
    assert items["mixed"]["retired"] == "OldPay"
    assert [entry["terms"][0] for entry in response["retired"]] == ["OldPay", "OldMail"]
