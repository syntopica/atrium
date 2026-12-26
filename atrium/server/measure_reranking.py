"""Measure warm inference with invented inputs only."""

from time import monotonic

from atrium.context.rerank_budget_s import RERANK_BUDGET_S
from atrium.rerank.cross_encoder import CrossEncoder


def measure_reranking() -> int:
    """Estimate the number of short pairs that fit in one rerank budget."""
    encoder = CrossEncoder()
    question = "Which tree bears apples?"
    sample = ["A small orchard contains apple trees and plum trees."] * 10
    encoder.score(question, sample[:1], float("inf"))
    start = monotonic()
    encoder.score(question, sample, start + RERANK_BUDGET_S * 2)
    return int(len(sample) * RERANK_BUDGET_S / max(monotonic() - start, 1e-6))
