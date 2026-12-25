"""Give each hosted memory its place in the order computers receive them in."""

from collections.abc import Iterable
from pathlib import Path

from atrium.forget.append_ledger import append_ledger
from atrium.forget.ledger_events import ledger_events
from atrium.server.hosted_order_file import hosted_order_file


def note_hosted(data: Path, job_keys: Iterable[str]) -> None:
    """Append, durably, each job key ``hosted.jsonl`` lacks; the caller holds the data lock."""
    listed = list(dict.fromkeys(job_keys))
    if not listed:
        return
    order = hosted_order_file(data)
    known = {line["job_key"] for line in ledger_events(order)}
    append_ledger(order, [{"job_key": job_key} for job_key in listed if job_key not in known])
