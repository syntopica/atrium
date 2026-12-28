"""A context answer from the memory server, in the local contract's shape."""

from pathlib import Path
from typing import Any

from atrium.context.context_response import context_response
from atrium.context.incomplete_retrieval import incomplete_retrieval
from atrium.context.routine_warnings import ROUTINE_WARNINGS
from atrium.hosted.call_hosted_tool import call_hosted_tool
from atrium.hosted.hosted_connection import hosted_connection
from atrium.hosted.hosted_context_limit import hosted_context_limit
from atrium.hosted.hosted_freshness import hosted_freshness
from atrium.hosted.hosted_wait_s import hosted_wait_s
from atrium.recall.project_workspace import project_workspace
from atrium.sync.sync_error import SyncError
from atrium.telemetry.compact_steps import compact_steps


def hosted_context_answer(  # noqa: PLR0913, PLR0917 -- mirrors the request envelope
    query: str, project: Path | None, limit: int, max_chars: int, lane: str, state: Path
) -> dict[str, Any] | None:
    """Ask the server; ``None`` when this computer has none or the server cannot say.

    Raises:
        SyncError: a server is configured and gave no usable answer.
    """
    if hosted_context_limit(lane, limit, max_chars):
        return None
    connection = hosted_connection(state)
    if connection is None:
        return None
    workspace = project_workspace(project) if project is not None else None
    if project is not None and workspace is None:
        return None  # the local path explains the refusal
    arguments: dict[str, Any] = {
        "query": query[:4000],  # the longest question the server takes
        "limit": limit,
        "max_chars": max_chars,
        "lane": lane,
    }
    if workspace is not None:
        arguments["project"] = workspace
    # The server counts the same seconds from its side; one more covers the way there and back.
    answer = call_hosted_tool(connection, "context", arguments, hosted_wait_s(lane) + 1.0)
    if (
        not isinstance(answer, dict)
        or not isinstance(answer.get("evidence"), list)
        or not isinstance(answer.get("warnings"), list)
        or not all(isinstance(warning, str) for warning in answer["warnings"])
        or not all(
            isinstance(item, dict) and isinstance(item.get("text"), str)
            for item in answer["evidence"]
        )
    ):
        raise SyncError("the server's context answer has another shape")
    response = context_response(query, project, workspace, limit, max_chars, lane, state)
    # How fresh this computer's own index is says nothing about the server's.
    own = [w for w in response["warnings"] if not w.startswith("refresh_")]
    # Routing and request metadata belong to the client even if a server echoes them.
    for field in ("evidence", "retired", "index_status", "requires_live_verification", "truncated"):
        if field in answer:
            response[field] = answer[field]
    response["steps"] = compact_steps(answer)
    response["freshness"] = hosted_freshness()
    sent = len(arguments["query"])
    response["route"].update(query_chars_requested=len(query), query_chars_sent=sent)
    if sent < len(query):
        own.append("hosted_query_truncated")
    response["warnings"] = [*own, *answer["warnings"]]
    if incomplete_retrieval(response):
        response["warnings"] = [w for w in response["warnings"] if w != "no_matches"]
    response["degraded"] = any(w not in ROUTINE_WARNINGS for w in response["warnings"])
    response["text_chars"] = sum(len(item["text"]) for item in answer["evidence"])
    return response
