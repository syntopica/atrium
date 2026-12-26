"""Answer one context request with the resident embedder and matrix."""

import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from atrium.context.context_from_index import context_from_index
from atrium.serve.deadline_reranker import DeadlineReranker
from atrium.serve.live_dense_generation import live_dense_generation
from atrium.serve.request_deadline import request_deadline
from atrium.serve.service_timeout_response import service_timeout_response

if TYPE_CHECKING:
    from atrium.context.context_embedder import ContextEmbedder
    from atrium.context.context_reranker import ContextReranker
    from atrium.context.retirement_cache import RetirementCache
    from atrium.serve.dense_matrix_holder import DenseMatrixHolder


def serve_context_request(  # noqa: PLR0913 -- shared retrieval resources
    request: dict[str, Any],
    index: Path,
    holder: "DenseMatrixHolder",
    embedder: "ContextEmbedder",
    reranker: "ContextReranker | None" = None,
    *,
    retirement_cache: "RetirementCache | None" = None,
) -> dict[str, Any]:
    """Run the shared context operation; refuse a request for another index.

    The client names the index it would have opened itself. Answering for a
    different one would be a confident answer from the wrong memory, so a
    mismatch is an error the client resolves by retrieving in-process.
    The deadline is taken first, so opening the store counts against it.
    """
    deadline = request_deadline(request)
    if deadline is not None and reranker is not None:
        reranker = DeadlineReranker(reranker, deadline)
    if Path(request["index"]).resolve() != index.resolve():
        return {"error": "index_mismatch"}
    if deadline is not None and time.monotonic() >= deadline:
        return service_timeout_response(
            request["query"],
            Path(request["project"]) if request.get("project") else None,
            request["limit"],
            request["max_chars"],
            request["lane"],
            Path(request["state"]) if request.get("state") else index.absolute().parent,
        )
    matrix, warnings = holder.current(live_dense_generation(index))
    result = context_from_index(
        index,
        request["query"],
        project=request.get("project"),
        limit=request["limit"],
        max_chars=request["max_chars"],
        lane=request["lane"],
        state=Path(request["state"]) if request.get("state") else None,
        embedder=embedder,
        dense_matrix=matrix,
        reranker=reranker,
        deadline=deadline,
        retirement_cache=retirement_cache,
    )
    if warnings:
        result["warnings"].extend(warnings)
        result["degraded"] = True
    return result
