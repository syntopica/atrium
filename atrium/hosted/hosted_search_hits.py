"""The ranked passages of a search, from the memory server."""

from dataclasses import fields
from pathlib import Path

from atrium.hosted.call_hosted_tool import call_hosted_tool
from atrium.hosted.hosted_connection import hosted_connection
from atrium.hosted.hosted_list import hosted_list
from atrium.retrieve.hit import Hit
from atrium.sync.sync_error import SyncError


def hosted_search_hits(
    state: Path, query: str, limit: int, workspace: str | None
) -> tuple[list[Hit], dict[str, list[str]]] | None:
    """Return the hits and each record's observed hosts; ``None`` without a server.

    Raises:
        SyncError: a server is configured and gave no usable answer.
    """
    connection = hosted_connection(state)
    if connection is None:
        return None
    arguments = {"query": query[:4000], "limit": min(limit, 20)}
    if workspace is not None:
        arguments["project"] = workspace
    items = hosted_list(call_hosted_tool(connection, "search", arguments, 20.0))
    names = [field.name for field in fields(Hit)]
    try:
        hits = [Hit(**{name: item[name] for name in names}) for item in items]
    except KeyError:
        raise SyncError("the server's search answer has another shape") from None
    return hits, {item["record_id"]: item["hosts"] for item in items if "hosts" in item}
