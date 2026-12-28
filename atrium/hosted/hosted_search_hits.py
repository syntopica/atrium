"""The ranked passages of a search, from the memory server."""

import sys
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
    question = query[:4000]
    arguments = {"query": question, "limit": min(limit, 20)}
    if workspace is not None:
        arguments["project"] = workspace
    items = hosted_list(call_hosted_tool(connection, "search", arguments, 20.0))
    names = [field.name for field in fields(Hit)]
    try:
        hits = [Hit(**{name: item[name] for name in names}) for item in items]
    except KeyError:
        raise SyncError("the server's search answer has another shape") from None
    if len(question) < len(query):
        print(
            f"atrium: hosted_query_truncated: searched only the first {len(question)} of {len(query)} characters",
            file=sys.stderr,
        )
    if arguments["limit"] != limit:
        print(f"atrium: hosted search limited to {arguments['limit']} hits", file=sys.stderr)
    return hits, {item["record_id"]: item["hosts"] for item in items if "hosts" in item}
