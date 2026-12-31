"""The `context` tool of the memory server."""

import time
from pathlib import Path
from typing import Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from atrium.context.context_deadline_error import ContextDeadlineError
from atrium.context.context_from_index import context_from_index
from atrium.hosted.hosted_wait_s import hosted_wait_s
from atrium.serve.deadline_reranker import DeadlineReranker
from atrium.serve.live_dense_generation import live_dense_generation
from atrium.server.engine import Engine
from atrium.server.feedback.receipts import Receipts
from atrium.server.hosted_context_response import hosted_context_response
from atrium.server.hosted_rerank_budget_s import hosted_rerank_budget_s
from atrium.server.sync_warnings import sync_warnings
from atrium.server.tools.access_note import access_note
from atrium.server.tools.calling_key import calling_key
from atrium.server.tools.check_limit import check_limit
from atrium.server.tools.check_question import check_question
from atrium.server.tools.hosted_project import hosted_project
from atrium.server.tools.refuse_unknown_arguments import refuse_unknown_arguments
from atrium.server.tools.tool_failure import tool_failure


def hosted_context(
    app: MCPServer, data: Path, engine: Engine, receipts: Receipts | None = None
) -> None:
    """Register `context` over the server folder ``data`` on ``app``."""

    @app.tool(
        name="context",
        annotations=ToolAnnotations(
            read_only_hint=True, destructive_hint=False, idempotent_hint=True
        ),
    )
    def run(  # noqa: PLR0913, PLR0917 -- the tool's own arguments
        ctx: Context,
        query: str,
        project: str | None = None,
        limit: int = 8,
        max_chars: int = 16000,
        lane: Literal["auto", "dense", "words"] = "auto",
    ) -> dict[str, Any]:
        """Return the evidence that answers ``query`` (limit 1 to 20, max_chars 1 to 40000).

        ``lane`` is `auto` for a question; `dense` skips the word search and answers sooner.
        """
        # Counted from here, so the wait for the questions before it is included.
        client_deadline = time.monotonic() + hosted_wait_s(lane)
        key = calling_key(ctx, "read")
        refuse_unknown_arguments(ctx, "context", {"query", "project", "limit", "max_chars", "lane"})
        check_question(query)
        check_limit("limit", limit, 20)
        check_limit("max_chars", max_chars, 40000)
        workspace = None if project is None else hosted_project(ctx, data, project)
        try:
            with engine.lock.until(client_deadline):
                matrix, warnings = (
                    (None, [])
                    if engine.holder is None
                    else engine.holder.current(live_dense_generation(engine.index))
                )
                ContextDeadlineError.check(client_deadline)
                response = context_from_index(
                    engine.index,
                    query,
                    workspace=workspace,
                    limit=limit,
                    max_chars=max_chars,
                    lane="words" if engine.words_only else lane,
                    state=data,
                    embedder=engine.embedder,
                    dense_matrix=matrix,
                    reranker=None
                    if engine.reranker is None
                    else DeadlineReranker(engine.reranker, client_deadline),
                    deadline=client_deadline,
                    rerank_budget_s=hosted_rerank_budget_s(lane),
                )
            ContextDeadlineError.check(client_deadline)
            response["warnings"].extend([*warnings, *sync_warnings(data)])
            answer = hosted_context_response(response)
            ContextDeadlineError.check(client_deadline)
        except ContextDeadlineError:
            access_note(ctx)["status"] = 504
            raise ToolError("the context request timed out") from None
        except Exception as error:
            raise tool_failure(ctx, "the context request failed", error) from None
        access_note(ctx)["records"] = [item["record_id"] for item in answer["evidence"]]
        if receipts is not None and "feedback" in key.permissions:
            request_id = receipts.issue(key, answer)
            if request_id:
                answer["request_id"] = request_id
        return answer
