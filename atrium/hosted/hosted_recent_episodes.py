"""The newest episodes of a project, from the memory server."""

from pathlib import Path

from atrium.hosted.call_hosted_tool import call_hosted_tool
from atrium.hosted.hosted_connection import hosted_connection
from atrium.hosted.hosted_list import hosted_list
from atrium.retrieve.hit import Hit


def hosted_recent_episodes(state: Path, workspace: str, limit: int) -> list[Hit] | None:
    """Return them newest first, or ``None`` when this computer has no server.

    Raises:
        SyncError: a server is configured and gave no usable answer.
    """
    connection = hosted_connection(state)
    if connection is None:
        return None
    arguments = {"project": workspace, "limit": min(limit, 20)}
    return [
        Hit(
            record_id=item["record_id"],
            text=item["text"],
            score=0.0,
            lane="recent",
            conversation_id=item["conversation_id"],
            source_sha256="",
            authored_at=item["authored_at"],
            provider="synthesis",
        )
        for item in hosted_list(call_hosted_tool(connection, "recall", arguments, 5.0))
    ]
