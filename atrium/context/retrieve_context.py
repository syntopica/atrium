"""The shared, read-only context operation for CLI and resident MCP."""

import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING, Any

from atrium.context.context_deadline_error import ContextDeadlineError
from atrium.context.context_hits import context_hits
from atrium.context.context_policy import ContextPolicy
from atrium.context.context_response import context_response
from atrium.context.context_steps import context_steps
from atrium.context.finalize_context import finalize_context
from atrium.context.incomplete_retrieval import incomplete_retrieval
from atrium.context.lazy_embedder import LazyEmbedder
from atrium.context.linked_hits import linked_hits
from atrium.context.ordered_candidates import ordered_candidates
from atrium.context.ready_for_context import ready_for_context
from atrium.context.record_pass import record_pass
from atrium.context.rerank_budget_s import RERANK_BUDGET_S
from atrium.context.rerank_populations import rerank_populations
from atrium.context.rerank_warnings import rerank_warnings
from atrium.context.route_context_passes import route_context_passes
from atrium.context.scoped_workspace import scoped_workspace
from atrium.context.select_current_evidence import select_current_evidence
from atrium.context.timed import timed
from atrium.context.validate_request import validate_request
from atrium.store.read_snapshot import read_snapshot

if TYPE_CHECKING:
    from atrium.context.context_embedder import ContextEmbedder
    from atrium.context.context_reranker import ContextReranker
    from atrium.context.dense_matrix import DenseMatrix
    from atrium.context.retirement_cache import RetirementCache
    from atrium.retrieve.hit import Hit


def retrieve_context(  # noqa: PLR0913 -- single shared public adapter contract
    connection: sqlite3.Connection,
    query: str,
    *,
    project: str | Path | None = None,
    limit: int = 8,
    max_chars: int = 16000,
    lane: str = "auto",
    embedder: "ContextEmbedder | None" = None,
    state: Path | None = None,
    dense_matrix: "DenseMatrix | None" = None,
    reranker: "ContextReranker | None" = None,
    workspace: str | None = None,
    deadline: float | None = None,
    retirement_cache: "RetirementCache | None" = None,
    rerank_budget_s: float = RERANK_BUDGET_S,
    policy: ContextPolicy | None = None,
) -> dict[str, Any]:
    """Combine scoped history with curated notes and bounded indexed links.

    ``max_chars`` bounds evidence text, not the JSON provenance envelope. Notes
    have a separate role-filtered pass using the same adaptive fusion; existing
    history fusion and embedding choices remain unchanged. No link reads files.
    ``workspace`` is an already resolved ``project``, for a caller whose projects
    are not folders of this machine; pass one of the two.
    Every index read of one request comes from a single snapshot.
    With ``reranker``, each population's fused candidates are reordered by it
    before links and evidence selection; off unless the caller passes one.
    """
    validate_request(query, limit, max_chars, lane)
    workspace = scoped_workspace(project, workspace)
    response = context_response(query, project, workspace, limit, max_chars, lane, state)
    policy = policy or ContextPolicy()
    depth = limit * 4
    try:
        with read_snapshot(connection):
            ContextDeadlineError.check(deadline)
            if not ready_for_context(connection, response):
                return finalize_context(response)
            dense = route_context_passes(connection, response, lane, workspace, dense_matrix)
            active_embedder = embedder if embedder is not None else LazyEmbedder()
            # The word lane's broad pass runs under a wall-clock budget, and an
            # exhausted budget returns nothing. Reported, that is "retrieval ran out
            # of time"; unreported, it is indistinguishable from "this is not in the
            # index", which is the one thing a memory must never say by accident.
            exhausted: set[str] = set()

            def collect(curated: bool) -> "tuple[list[Hit], int]":
                name = "curated" if curated else "history"
                ContextDeadlineError.check(deadline)
                hits, ms = timed(
                    lambda: context_hits(
                        connection,
                        query,
                        depth,
                        response["route"][name + "_lane"],
                        active_embedder,
                        curated=curated,
                        workspace=None if curated else workspace,
                        exhausted=exhausted,
                        dense_matrix=dense,
                        deadline=deadline,
                    )
                )
                record_pass(response, name, len(hits), ms, deadline)
                return hits, ms

            try:
                (notes, curated_ms), (history, history_ms) = collect(True), collect(False)
            except (OSError, RuntimeError, ValueError):
                if lane not in ("auto", "dense"):
                    raise
                response["route"].update(curated_lane="words", history_lane="words")
                response["warnings"].append("semantic_unavailable_lexical_fallback")
                (notes, curated_ms), (history, history_ms) = collect(True), collect(False)
            reranked = None
            if reranker is not None:
                history, notes, reranked = rerank_populations(
                    reranker, query, (history, notes), depth, rerank_budget_s
                )
                response["warnings"].extend(rerank_warnings(reranked))
                response["steps"].append(reranked)
                ContextDeadlineError.check(deadline)
            if (
                policy.minimum_peak is not None
                and reranked
                and reranked["applied"]
                and reranked["scored"]
                and not exhausted
                and not incomplete_retrieval(response)
                and max(hit.score for hit in history + notes) < policy.minimum_peak
            ):
                response["abstained"] = "weak_evidence"
                return finalize_context(response)
            (links, warnings), links_ms = timed(
                lambda: linked_hits(connection, notes[:limit], depth, diverse=policy.diverse_links)
            )
            response["warnings"].extend(sorted(exhausted) + warnings)
            response["steps"] = context_steps(
                response,
                workspace,
                depth,
                limit,
                counts=(len(history), len(notes), len(links)),
                times=(history_ms, curated_ms, links_ms),
            )
            if reranked is not None:
                response["steps"].append(reranked)
            ContextDeadlineError.check(deadline)
            candidates = ordered_candidates(
                history,
                notes,
                links,
                reranked,
                diverse=policy.diverse_links,
            )
            select_current_evidence(
                connection,
                response,
                candidates,
                retirement_cache,
                deadline,
                policy=policy,
            )
    except ContextDeadlineError:
        response["index_status"] = "unavailable"
        response["warnings"].append("context_service_timeout")
    except (sqlite3.Error, RuntimeError, OSError):
        response["index_status"] = "unavailable"
        response["warnings"].append("index_unavailable_or_incompatible")
    return finalize_context(response)
