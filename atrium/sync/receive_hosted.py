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
    refused = SyncError("the server's answer to the hosted memories is not understood")
    restarted = passed = False
    while True:
        after = memory.hosted_after
        answer = server_request(connection, "GET", f"/sync/hosted?after={after}")
        last = answer.get("last") if isinstance(answer, dict) else None
        items = answer.get("records") if isinstance(answer, dict) else None
        # The server takes a position of 18 digits at most: a longer one must never be saved.
        if type(last) is not int or not 0 <= last < 10**18 or not isinstance(items, list):
            raise refused
        if items and last <= after:
            raise refused
        if last < after:
            # The server was restored from an older copy: read it all again, once.
            if restarted:
                raise refused
            restarted, passed, memory.hosted_after = True, False, 0
            continue
        # An answer without records was read to the end, so only one in a row can move.
        if passed and not items and last > after:
            raise refused
        passed = not items and last > after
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
        memory.hosted_after = last
        # A position that moved without records is saved once the next answer is good.
        if items or last == after:
            memory.save()
        if not items and last == after:
            return
