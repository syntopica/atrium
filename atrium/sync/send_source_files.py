"""Send the four files from which the server applies this computer's decisions."""

from atrium.sync.connection import Connection
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError
from atrium.sync.sync_report import SyncReport


def send_source_files(connection: Connection, files: dict[str, bytes], report: SyncReport) -> None:
    """Replace each one whole; one over the server's 4 MiB is counted and left.

    Raises:
        SyncError: the server's ledger has more events than this one.
    """
    for name, content in files.items():
        if len(content) > 4 * 1024 * 1024:
            report.refuse("too_large")
            continue
        try:
            server_request(connection, "PUT", f"/sync/files/{name}", content)
        except SyncError as error:
            if error.status != 409:  # noqa: PLR2004 -- the shorter ledger
                raise
            raise SyncError(
                f"the server has more events in its {name} ledger than this computer: "
                "bring this ledger up to date, then sync again"
            ) from None
