"""Recognize missing retrieval coverage in current responses and prior logs."""

from typing import Any


def incomplete_retrieval(response: dict[str, Any]) -> bool:
    """A full top-k is routine. An interrupted or missing lane is inconclusive."""
    warnings = response.get("warnings") or []
    if not isinstance(warnings, (list, tuple)):
        return True
    for warning in warnings:
        if not isinstance(warning, str):
            return True
        if warning == "rerank_unavailable_fused_order":
            # Older readers reported a failed model even for an empty pool.
            steps = response.get("steps")
            if isinstance(steps, list) and any(
                isinstance(step, dict)
                and step.get("pass") == "rerank"
                and type(step.get("candidates")) is int
                and step["candidates"] == 0
                for step in steps
            ):
                continue
            return True
        if warning in (
            "lexical_budget_exhausted",
            "hosted_query_truncated",
            "dense_hits_stale_dropped",
            "rerank_partial_fused_tail",
        ) or warning.endswith("_lexical_fallback"):
            return True
    return False
