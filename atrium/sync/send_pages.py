"""Send the page list, then the pages the server asks for."""

import json
from dataclasses import asdict

from atrium.sync.batch_items import batch_items
from atrium.sync.connection import Connection
from atrium.sync.exported_page import ExportedPage
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError
from atrium.sync.sync_report import SyncReport


def send_pages(
    connection: Connection,
    listed: dict[str, str],
    pages: dict[str, ExportedPage],
    report: SyncReport,
    *,
    confirm_removal: bool,
) -> None:
    """Make the server hold the pages of ``listed``.

    Raises:
        SyncError: the list would remove too many pages without confirmation.
    """
    providers = sorted(connection.pages)
    body = {"pages": listed, "confirm_removal": confirm_removal, "providers": providers}
    try:
        answer = server_request(connection, "POST", "/sync/pages/list", body)
    except SyncError as error:
        count = error.detail.get("would_remove") if isinstance(error.detail, dict) else None
        if error.status != 409 or not isinstance(count, int):  # noqa: PLR2004
            raise
        raise SyncError(
            f"the server would remove {count} pages, more than a tenth of them: "
            "if that is intended, run `atrium sync --confirm-removal`"
        ) from None
    wanted = answer.get("wanted") if isinstance(answer, dict) else None
    removed = answer.get("removed") if isinstance(answer, dict) else None
    if not isinstance(wanted, list) or not isinstance(removed, list):
        raise SyncError("the server's answer to the page list is not understood")
    report.pages_removed = len(removed)
    report.pages_held = answer.get("held", 0)  # absent from an older server
    encoded = ((name, json.dumps(asdict(pages[name])).encode()) for name in wanted if name in pages)
    for batch in batch_items(encoded, lambda _name: report.refuse("too_large")):
        content = b'{"pages":[' + b",".join(page for _, page in batch) + b"]}"
        result = server_request(connection, "POST", "/sync/pages", content)
        stored = result.get("stored") if isinstance(result, dict) else None
        if not isinstance(stored, list):
            raise SyncError("the server's answer to the pages is not understood")
        for name, _ in batch:
            if name in stored:
                report.pages_sent += 1
            else:
                report.refuse("invalid")
