"""The episodes naming one file, from the memory server."""

from pathlib import Path
from typing import Any

from atrium.hosted.call_hosted_tool import call_hosted_tool
from atrium.hosted.hosted_connection import hosted_connection
from atrium.hosted.hosted_list import hosted_list


def hosted_file_episodes(
    state: Path, workspace: str, file: str, limit: int
) -> list[dict[str, Any]] | None:
    """Return them newest first, or ``None`` when this computer has no server.

    Raises:
        SyncError: a server is configured and gave no usable answer.
    """
    connection = hosted_connection(state)
    if connection is None:
        return None
    arguments = {"project": workspace, "file": file, "limit": min(limit, 20)}
    return hosted_list(call_hosted_tool(connection, "file_context", arguments, 5.0))
