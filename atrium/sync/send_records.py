"""Post the pending records and settle each one the server answers for."""

from collections.abc import Iterable

from atrium.sync.batch_items import batch_items
from atrium.sync.connection import Connection
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError
from atrium.sync.sync_report import SyncReport
from atrium.sync.sync_state import SyncState


def send_records(
    connection: Connection,
    pending: Iterable[tuple[str, bytes]],
    state: SyncState,
    report: SyncReport,
) -> None:
    """Send ``pending`` in batches; a batch with no answer stays unsettled.

    A refused record is settled too: it goes again when its digest changes or a
    comparison wants it.
    """

    def too_large(job_key: str) -> None:
        state.records[job_key][2] = True
        report.refuse("too_large")

    for batch in batch_items(pending, too_large):
        body = b'{"records":[' + b",".join(encoded for _, encoded in batch) + b"]}"
        try:
            answer = server_request(connection, "POST", "/sync/records", body)
        except SyncError as error:
            if error.status != 409:  # noqa: PLR2004 -- missing source policy
                raise
            raise SyncError("the source computer must sync first", error.status) from None
        results = answer.get("results") if isinstance(answer, dict) else None
        if not isinstance(results, dict):
            raise SyncError("the server's answer to the records is not understood")
        for job_key, _ in batch:
            # A job key the server cannot read is answered under "".
            status = results.get(job_key, results.get(""))
            if status in ("stored", "held"):
                report.sent += 1
            elif status in ("forgotten", "excluded", "invalid"):
                report.refuse(status)
            else:
                raise SyncError("the server's answer to the records is not understood")
            state.records[job_key][2] = True
        state.save_if_due()
