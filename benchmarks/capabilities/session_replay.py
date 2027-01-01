"""Measure repeated retrieval costs without exposing the frozen questions or responses."""

import json
import sys
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from random import Random

from tokenizers import Tokenizer

from atrium.embed.cached_model_file import cached_model_file
from atrium.embed.model_is_cached import model_is_cached
from atrium.embed.model_repo import MODEL_REPO
from atrium.store.open_store import open_store
from benchmarks.capabilities.inventory import inventory
from benchmarks.capabilities.rankings import rankings
from benchmarks.capabilities.session_cost import session_cost


def session_replay(folder: Path) -> dict[str, dict[str, int]]:
    """Reuse only exact frozen excerpts within a project, without changing retrieval."""
    if not model_is_cached():
        raise ValueError("Require cached embedding model")
    tokenizer = Tokenizer.from_file(cached_model_file(MODEL_REPO, "tokenizer.json"))

    @lru_cache(maxsize=256)
    def tokens(text: str) -> int:
        return len(tokenizer.encode(text, add_special_tokens=False).ids)

    items, questions = inventory(folder)
    documents = {row["id"]: row for row in items}
    turns = []
    with closing(open_store(Path(":memory:"))) as db:
        for case, orders, _, interrupted in rankings(db, items, questions):
            if interrupted:
                raise ValueError("Incomplete lexical replay")
            passages = [
                (key, documents[key]["source"], documents[key]["text"])
                for key in orders["fused"][:8]
            ]
            turns.append((case["project"], passages, set(case["required"])))
    report = {str(window): session_cost(turns, window, tokens) for window in (0, 1, 3, 14)}
    random = Random(317)
    orders_to_test = [random.sample(turns, len(turns)) for _ in range(100)]
    for keep in (0, 1, 2, 3, 4, 5, 6, 7, 8):
        result = session_cost(turns, 14, tokens, keep=keep)
        trials = [session_cost(order, 14, tokens, keep=keep) for order in orders_to_test]
        result["min_reset_complete"] = min(t["complete_after_reset"] for t in trials)
        result["max_reset_complete"] = max(t["complete_after_reset"] for t in trials)
        result["min_tokens"] = min(t["tokens"] for t in trials)
        result["max_tokens"] = max(t["tokens"] for t in trials)
        report[f"keep_{keep}"] = result
    return report


if __name__ == "__main__":
    print(json.dumps(session_replay(Path(sys.argv[1])), indent=2))
