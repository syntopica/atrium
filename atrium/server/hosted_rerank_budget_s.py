"""How long the memory server may rerank the candidates of one question."""

from atrium.context.rerank_budget_s import RERANK_BUDGET_S


def hosted_rerank_budget_s(lane: str) -> float:
    """Return the seconds: long enough for all 64 candidates, except for the prompt hooks.

    Owner's choice, 2026-12-27: the server may take longer than a computer. All
    64 took 3.1 to 5.7 s on its four cores. Every prompt waits for the dense
    lane, so that one keeps the shorter budget.
    """
    return RERANK_BUDGET_S if lane == "dense" else 8.0
