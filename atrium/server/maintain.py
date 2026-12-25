"""Bring the index up to what the server folder holds."""

import logging
import threading
from collections.abc import Callable
from functools import partial
from pathlib import Path

from atrium.erase.erased_conversations_file import erased_conversations_file
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.review.review_ledger_file import review_ledger_file
from atrium.server.apply_reviews import apply_reviews
from atrium.server.apply_when_changed import apply_when_changed
from atrium.server.embed_received import embed_received
from atrium.server.rebuild_index import rebuild_index
from atrium.server.remove_unwanted import remove_unwanted
from atrium.server.replay_pending import replay_pending


def maintain(data: Path, engine_lock: threading.Lock, words_only: bool) -> None:
    """Finish interrupted imports, apply deletions, decisions and recipes, then embed.

    Each step runs whatever became of the others: a damaged file must not keep
    a forgotten record on the server.
    """
    ledger = forget_ledger_file({"ATRIUM_STATE": str(data)})
    removals = [ledger, erased_conversations_file(data)]
    reviews = [review_ledger_file({"ATRIUM_STATE": str(data)})]
    recipes = data / "synthesis" / "active-recipe.json"
    steps: list[tuple[str, Callable[[], object]]] = [
        ("replay", partial(replay_pending, data)),
        ("removals", partial(apply_when_changed, data, "removals", removals, remove_unwanted)),
        ("reviews", partial(apply_when_changed, data, "reviews", reviews, apply_reviews)),
        ("recipes", partial(apply_when_changed, data, "recipes", [recipes], rebuild_index)),
    ]
    if not words_only:
        steps.append(("vectors", partial(embed_received, data, engine_lock)))
    for name, step in steps:
        try:
            step()
        except Exception as error:
            # The error text can quote a record, so only its kind is logged.
            logging.getLogger(__name__).error("%s failed: %s", name, type(error).__name__)
