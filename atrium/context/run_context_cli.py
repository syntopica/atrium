"""JSON command-line rendering of the shared context contract."""

import json
import secrets
import sys
import time
from pathlib import Path

from atrium.context.context_from_index import context_from_index
from atrium.context.sanitize_context_response import sanitize_context_response
from atrium.context.stamp_serving import stamp_serving
from atrium.hosted.hosted_configuration import hosted_configuration
from atrium.hosted.hosted_context_answer import hosted_context_answer
from atrium.hosted.hosted_context_limit import hosted_context_limit
from atrium.rerank.cross_encoder import CrossEncoder
from atrium.serve.context_socket_path import context_socket_path
from atrium.serve.request_context_service import request_context_service
from atrium.serve.service_timeout_response import service_timeout_response
from atrium.sync.sync_error import SyncError
from atrium.telemetry.append_query_event import append_query_event

# Below the prompt hook's 10 s kill, leaving room for interpreter startup: a
# late answer is discarded by the hook anyway, an explicit timeout is not.
_SERVICE_TIMEOUT_S = 7.0


def run_context_cli(  # noqa: PLR0913, PLR0917 -- parser wiring
    index: Path,
    query: str,
    project: Path | None,
    limit: int,
    max_chars: int,
    lane: str,
    state: Path,
) -> int:
    """Ask the memory server when one is chosen, then the resident service, then this process.

    Writes structured output even when the selected store is unavailable.
    """
    started = time.perf_counter()
    # The service resolves a relative project against its own directory, finds
    # no repository there and fails, so `--project .` -- the form the agent
    # guidance prescribes -- fell back to a cold in-process scan on every call
    # (14 s against 79 ms served, 2026-10-14). The MCP adapter already resolves.
    project = project.expanduser().resolve() if project is not None else None
    request_id = secrets.token_hex(16)
    warnings = []
    timeout = _SERVICE_TIMEOUT_S
    served_by = "hosted"
    fallback = None
    try:
        result = hosted_context_answer(query, project, limit, max_chars, lane, state)
    except SyncError as error:
        print(f"atrium: answering from this computer: {error}", file=sys.stderr)
        fallback = "hosted_unavailable"
        warnings, result = [fallback], None
        if lane == "dense":  # the prompt hook's 10 s cover both attempts
            timeout = max(2.0, _SERVICE_TIMEOUT_S - (time.perf_counter() - started))
    if result is None:
        if fallback is None and hosted_configuration(state) is not None:
            fallback = hosted_context_limit(lane, limit, max_chars) or "hosted_project_unsupported"
        request = {
            "request_id": request_id,
            "index": str(index),
            "query": query,
            "project": str(project) if project is not None else None,
            "limit": limit,
            "max_chars": max_chars,
            "lane": lane,
            "state": str(state),
            "timeout_s": timeout,
        }
        served_by = "service"
        try:
            result = request_context_service(context_socket_path(state), request, timeout)
        except TimeoutError:
            result = service_timeout_response(query, project, limit, max_chars, lane, state)
            served_by = "service_timeout"
        except (OSError, ValueError):
            pass
        if result is None or "error" in result:
            result = context_from_index(
                index,
                query,
                project=project,
                limit=limit,
                max_chars=max_chars,
                lane=lane,
                state=state,
                reranker=CrossEncoder(),
            )
            served_by = "in_process"
    if warnings:
        result["warnings"] = [*result.get("warnings", []), *warnings]
        result["degraded"] = True
    result.setdefault("route", {}).update(
        configured_reader="hosted" if served_by == "hosted" or fallback else "local",
        local_index_present=index.is_file(),
        fallback_reason=fallback,
    )
    result.setdefault("freshness", {}).setdefault("source_age_seconds", None)
    result = sanitize_context_response(result)
    stamp_serving(result, served_by, started, request_id)
    append_query_event(state, result, "cli.context")
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    return 1 if result["index_status"] == "unavailable" else 0
