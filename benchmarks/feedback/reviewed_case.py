"""Contract for the offline private replay."""

from typing import TypedDict


class ReviewedCase(TypedDict):
    """One verified, independently reviewed question and its frozen pool."""

    split: str
    question: str
    session: str
    project: str
    language: str
    intent: str
    asked: str
    reviewed: str
    verified: bool
    independent: bool
    order: list[str]
    required: list[str]
    stale: list[str]
    lineages: dict[str, str]
    kinds: dict[str, str]
    baseline_ms: float
    shadow_ms: float
