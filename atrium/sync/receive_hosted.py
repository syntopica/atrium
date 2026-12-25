"""Fetch every hosted memory the server noted since the last pass."""

from pathlib import Path

from atrium.erase.read_erased import read_erased
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forgotten_ids import forgotten_ids
from atrium.review.review_ledger_file import review_ledger_file
from atrium.review.review_states import review_states
from atrium.store.read_excluded_conversations import read_excluded_conversations
from atrium.sync.connection import Connection
from atrium.sync.keep_hosted_record import keep_hosted_record
from atrium.sync.open_served_index import open_served_index
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError
from atrium.sync.sync_report import SyncReport
from atrium.sync.sync_state import SyncState


def receive_hosted(
    connection: Connection, state: Path, index: Path, memory: SyncState, report: SyncReport
) -> None:
    """Ask from ``memory.hosted_after`` until the server has no more.

    The position is saved once its records are written, and asking from it is
    what tells the server they arrived, so the last request is the receipt.
    """
    store = open_served_index(index)
    try:
        excluded = frozenset(read_excluded_conversations(store) | read_erased(state))
    finally:
        store.close()
    forgotten = forgotten_ids(forget_ledger_file())
    reviews = review_states(review_ledger_file())
    restarted = False
    while True:
        after = memory.hosted_after
        answer = server_request(connection, "GET", f"/sync/hosted?after={after}")
        last = answer.get("last") if isinstance(answer, dict) else None
        items = answer.get("records") if isinstance(answer, dict) else None
        if not isinstance(last, int) or not isinstance(items, list) or (items and last <= after):
            raise SyncError("the server's answer to the hosted memories is not understood")
        if last < after:
            # The server was restored from an older copy: read it all again, once.
            if restarted:
                raise SyncError("the server's answer to the hosted memories is not understood")
            restarted, memory.hosted_after = True, 0
            continue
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
        if last != after:
            memory.hosted_after = last
            memory.save()
        elif not items:
            return
