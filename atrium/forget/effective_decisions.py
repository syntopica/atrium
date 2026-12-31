"""Resolve the decisions that still exclude records in this instance."""

from pathlib import Path
from typing import Any

from atrium.forget.latest_events import latest_events
from atrium.forget.rank_retired import rank_retired


def effective_decisions(ledger: Path) -> dict[str, dict[str, Any]]:
    """Only the recognized automatic retirement rule may become a ranking hint."""
    latest = latest_events(ledger)
    if not rank_retired(ledger):
        return latest
    return {
        key: event
        for key, event in latest.items()
        if not (
            event.get("rule") == "retired"
            and type(event.get("rule_version")) is int
            and event["rule_version"] == 1
            and event["event"] == "forget"
            and isinstance(event.get("detail"), str)
            and event["detail"].strip()
            and set(event) == {"at", "detail", "event", "record_id", "rule", "rule_version"}
        )
    }
