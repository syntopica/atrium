"""Run private frozen questions locally and emit aggregates only."""

import json
import math
import sys
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from tokenizers import Tokenizer

from atrium.embed.cached_model_file import cached_model_file
from atrium.embed.model_is_cached import model_is_cached
from atrium.embed.model_repo import MODEL_REPO
from atrium.store.open_store import open_store
from benchmarks.capabilities.inventory import inventory
from benchmarks.capabilities.link_stress import link_stress
from benchmarks.capabilities.measure import measure
from benchmarks.capabilities.rankings import rankings


def replay(folder: Path) -> dict[str, dict[str, float]]:
    """Hold no persistent index and never return questions, passages or paths."""
    if not model_is_cached():
        raise ValueError("Require cached embedding model")
    items, questions = inventory(folder)
    documents = {r["id"]: r for r in items}
    tokenizer = Tokenizer.from_file(cached_model_file(MODEL_REPO, "tokenizer.json"))
    totals: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    times: dict[str, list[float]] = defaultdict(list)
    with TemporaryDirectory() as root, closing(open_store(Path(root) / "fixture.db")) as db:
        for case, orders, latencies, interrupted in rankings(db, items, questions):
            for name, metrics in measure(case, orders, latencies, documents, tokenizer):
                times[name].append(metrics.pop("ms"))
                for metric, value in metrics.items():
                    totals[name][metric] += value
                totals[name]["interrupted"] += int(interrupted and name != "dense")
    for name, values in times.items():
        totals[name]["p95_ms"] = round(sorted(values)[math.ceil(len(values) * 0.95) - 1], 2)
    for mode, counts in link_stress(tokenizer).items():
        totals["stress_" + mode].update(counts)
    return dict(totals)


if __name__ == "__main__":
    print(json.dumps(replay(Path(sys.argv[1])), indent=2))
