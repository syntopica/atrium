"""The record ids an ingest must turn away."""

from pathlib import Path

from atrium.forget.effective_decisions import effective_decisions


def forgotten_ids(ledger: Path) -> frozenset[str]:
    """Return every record with an effective exclusion."""
    return frozenset(
        record_id
        for record_id, event in effective_decisions(ledger).items()
        if event["event"] == "forget"
    )
