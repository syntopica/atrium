"""Allowed controls for offline replay."""

from pathlib import Path
from typing import NotRequired, TypedDict

from atrium.context.context_reranker import ContextReranker


class Settings(TypedDict):
    """Use production defaults except for an explicit lexical baseline."""

    state: Path
    workspace: NotRequired[str | None]
    limit: NotRequired[int]
    max_chars: NotRequired[int]
    reranker: NotRequired[ContextReranker | None]
    lane: NotRequired[str]
