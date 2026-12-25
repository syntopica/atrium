"""Send the four files from which the server applies this computer's decisions."""

from atrium.sync.connection import Connection
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError


def send_source_files(connection: Connection, files: dict[str, bytes]) -> None:
    """Replace each one whole.

    Raises:
        SyncError: a file is over the server's 4 MiB, which would leave its
            decisions unapplied, or the server's ledger has more events.
    """
    for name, content in files.items():
        if len(content) > 4 * 1024 * 1024:
            raise SyncError(
                f"the {name} file is over the server's limit of 4 MiB: nothing more sent"
            )
        try:
            server_request(connection, "PUT", f"/sync/files/{name}", content)
        except SyncError as error:
            if error.status != 409:  # noqa: PLR2004 -- the shorter ledger
                raise
            raise SyncError(
                f"the server has more events in its {name} ledger than this computer: "
                "bring this ledger up to date, then sync again"
            ) from None
