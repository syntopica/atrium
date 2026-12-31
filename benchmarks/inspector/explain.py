"""Replay a known passage in a dedicated single-threaded benchmark process."""

import sqlite3
from typing import Unpack
from unittest.mock import patch

from atrium.context.incomplete_retrieval import incomplete_retrieval
from atrium.context.ordered_candidates import ordered_candidates
from atrium.context.retrieve_context import retrieve_context
from atrium.context.select_evidence import select_evidence
from atrium.store.read_snapshot import read_snapshot
from benchmarks.inspector.candidate_loss import candidate_loss
from benchmarks.inspector.passage import Passage
from benchmarks.inspector.selection_loss import selection_loss
from benchmarks.inspector.settings import Settings
from benchmarks.inspector.source_status import source_status


def explain(
    connection: sqlite3.Connection,
    query: str,
    passage: Passage,
    **settings: Unpack[Settings],
) -> str:
    """Observe production ordering and selection without persisting the candidate pool."""
    with (
        read_snapshot(connection),
        patch(
            "atrium.context.retrieve_context.ordered_candidates", wraps=ordered_candidates
        ) as order,
        patch("atrium.context.select_current_evidence.select", wraps=select_evidence) as select,
    ):
        result = retrieve_context(
            connection,
            query,
            lane=settings.get("lane", "words"),
            state=settings["state"],
            workspace=settings.get("workspace"),
            limit=settings.get("limit", 8),
            max_chars=settings.get("max_chars", 16000),
            reranker=settings.get("reranker"),
        )
        if result["index_status"] not in ("ready", "empty") or incomplete_retrieval(result):
            return "unfinished"
        status = source_status(connection, passage, settings.get("workspace"))
        if status != "eligible":
            return status
        if not select.called or not order.called:
            return "unknown"
        rows = select.call_args.args[0]
        if any(hit.record_id == passage.record_id for hit, _, _ in rows):
            return selection_loss(passage, rows, result)
        history, notes, links, _ = order.call_args.args
        return candidate_loss(passage.record_id, history, notes, links)
