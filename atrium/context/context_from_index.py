"""Open the selected index read-only for a shared adapter request."""

import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING, Any

from atrium.context.context_response import context_response
from atrium.context.rerank_budget_s import RERANK_BUDGET_S
from atrium.context.retrieve_context import retrieve_context
from atrium.context.scoped_workspace import scoped_workspace
from atrium.context.validate_request import validate_request
from atrium.store.erasure_unfinished_error import ErasureUnfinishedError
from atrium.store.open_admitted_store import open_admitted_store

if TYPE_CHECKING:
    from atrium.context.context_embedder import ContextEmbedder
    from atrium.context.context_policy import ContextPolicy
    from atrium.context.context_reranker import ContextReranker
    from atrium.context.dense_matrix import DenseMatrix
    from atrium.context.retirement_cache import RetirementCache


def context_from_index(  # noqa: PLR0913 -- shared adapter contract
    index: Path,
    query: str,
    *,
    project: str | Path | None = None,
    limit: int = 8,
    max_chars: int = 16000,
    lane: str = "auto",
    state: Path | None = None,
    embedder: "ContextEmbedder | None" = None,
    dense_matrix: "DenseMatrix | None" = None,
    reranker: "ContextReranker | None" = None,
    workspace: str | None = None,
    deadline: float | None = None,
    retirement_cache: "RetirementCache | None" = None,
    rerank_budget_s: float = RERANK_BUDGET_S,
    policy: "ContextPolicy | None" = None,
) -> dict[str, Any]:
    """Turn an unavailable store into explicit structured degradation."""
    validate_request(query, limit, max_chars, lane)
    resolved = scoped_workspace(project, workspace)
    try:
        connection = open_admitted_store(index)
    except (OSError, sqlite3.Error, RuntimeError) as error:
        result = context_response(query, project, resolved, limit, max_chars, lane, state)
        result["index_status"] = "unavailable"
        result["degraded"] = True
        result["warnings"].append(
            "erasure_unfinished"
            if isinstance(error, ErasureUnfinishedError)
            else "index_unavailable_or_incompatible"
        )
        return result
    try:
        result = retrieve_context(
            connection,
            query,
            project=project,
            limit=limit,
            max_chars=max_chars,
            lane=lane,
            state=state,
            embedder=embedder,
            dense_matrix=dense_matrix,
            reranker=reranker,
            workspace=workspace,
            deadline=deadline,
            retirement_cache=retirement_cache,
            rerank_budget_s=rerank_budget_s,
            policy=policy,
        )
        # The directory holding the path, not the file's target: the index may be
        # a link from the state directory to a cache volume.
        if state is not None and index.absolute().parent.resolve() != state.resolve():
            result["freshness"] = {"status": "unknown", "last_refresh": None, "source": None}
            result["warnings"].append("index_state_mismatch")
            result["degraded"] = True
        return result
    finally:
        connection.close()
