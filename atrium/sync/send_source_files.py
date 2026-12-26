"""Send the four files from which the server applies this computer's decisions."""

from atrium.sync.connection import Connection
from atrium.sync.request_limit_mib import request_limit_mib
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError


def send_source_files(connection: Connection, files: dict[str, bytes]) -> None:
    """Replace each one whole.

    Raises:
        SyncError: a file is over the server's 32 MiB, which would leave its
            decisions unapplied, or the two ledgers differ.
    """
    for name, content in files.items():
        limit = request_limit_mib("PUT", f"/sync/files/{name}")
        if len(content) > limit * 1024 * 1024:
            raise SyncError(
                f"the {name} file is over the server's limit of {limit} MiB: nothing more sent"
            )
        try:
            server_request(connection, "PUT", f"/sync/files/{name}", content)
        except SyncError as error:
            if error.status != 409:  # noqa: PLR2004 -- divergent ledgers
                raise
            raise SyncError(
                f"the {name} ledger on the server differs from this computer's history: "
                "bring this ledger up to date, then sync again"
            ) from None
