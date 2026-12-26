"""Apply one hosted batch under the same lock as owner decisions."""

from pathlib import Path
from typing import Any

from atrium.erase.read_erased import read_erased
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forgotten_ids import forgotten_ids
from atrium.review.decision_lock import decision_lock
from atrium.review.review_ledger_file import review_ledger_file
from atrium.review.review_states import review_states
from atrium.store.read_excluded_conversations import read_excluded_conversations
from atrium.sync.keep_hosted_record import keep_hosted_record
from atrium.sync.open_served_index import open_served_index
from atrium.sync.sync_report import SyncReport


def receive_hosted_batch(items: list[Any], state: Path, index: Path, report: SyncReport) -> None:
    """Take a fresh snapshot after the request, held stable until the last write."""
    with decision_lock(state):
        store = open_served_index(index)
        try:
            excluded = frozenset(read_excluded_conversations(store) | read_erased(state))
        finally:
            store.close()
        forgotten = forgotten_ids(forget_ledger_file())
        reviews = review_states(review_ledger_file())
        for item in items:
            received = item.get("record") if isinstance(item, dict) else None
            keep_hosted_record(
                received,
                registry=state / "synthesis",
                index=index,
                forgotten=forgotten,
                excluded=excluded,
                reviews=reviews,
                report=report,
            )
