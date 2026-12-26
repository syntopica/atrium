"""Summarize acknowledgments without reading a memory's content."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from atrium.forget.ledger_events import ledger_events
from atrium.server.hosted_order_file import hosted_order_file
from atrium.server.read_keys import read_keys


def sync_progress(data: Path) -> dict[str, Any]:
    """Report the newest sync acknowledgment and what each computer still lacks.

    ``unacknowledged`` counts the memories at least one active computer has not
    received; only the source can put them back on a rebuilt server.
    """
    total = len(ledger_events(hosted_order_file(data)))
    behind: dict[str, int] = {}
    by_source = total
    last = None
    for key in read_keys(data).values():
        if "sync" not in key.permissions:
            continue
        path = data / "receipts" / (key.key_id + ".json")
        receipt = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        if not isinstance(receipt, dict):
            raise ValueError("invalid sync receipt")
        received = receipt.get("received", 0)
        if type(received) is not int or not 0 <= received <= total:
            raise ValueError("invalid sync receipt position")
        behind[key.name] = total - received
        if key.source:
            by_source = total - received
        if stamp := receipt.get("last_sync"):
            moment = datetime.fromisoformat(stamp)
            if last is None or moment > last:
                last = moment
    return {
        "last_sync": last.isoformat() if last else None,
        "unacknowledged": max(behind.values(), default=total),
        "unacknowledged_by_source": by_source,
        "computers": behind,
    }
