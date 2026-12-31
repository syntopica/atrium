"""Serve a single local snapshot with a separately budgeted conversation."""

import json
from argparse import Namespace
from pathlib import Path

from atrium.context.context_from_index import context_from_index
from atrium.context.context_policy import ContextPolicy
from atrium.context.sanitize_context_response import sanitize_context_response
from atrium.rerank.cross_encoder import CrossEncoder


def run_context_plus(args: Namespace, state: Path) -> int:
    """Keep the original response separate from the optional extra passage."""
    policy = ContextPolicy(history_chars=args.history_chars)
    result = context_from_index(
        args.index,
        args.query,
        project=args.project,
        limit=args.limit,
        max_chars=args.max_chars,
        lane=args.lane,
        state=state,
        reranker=CrossEncoder(),
        policy=policy,
    )
    extra = result.pop("history_supplement", None)
    result["served_by"] = "in_process"
    unavailable = result["index_status"] == "unavailable"
    print(
        json.dumps(
            {
                "context": sanitize_context_response(result),
                "history_supplement": None if unavailable else extra,
            },
            allow_nan=False,
        )
    )
    return int(unavailable)
