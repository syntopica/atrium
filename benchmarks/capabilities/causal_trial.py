"""Contrast word overlap and a surrogate query with explicit causal references."""

from collections import Counter
from time import perf_counter


def causal_trial() -> dict[str, dict[str, float]]:
    """Treat an unsupported answer on a false premise as a failure."""
    documents = {
        "failure": "mail delivery failed because relay timeout",
        "cause": "relay timeout because queue saturated",
        "other": "mail delivery paused because maintenance",
        "fallo": "envío fallido por demora del servidor",
        "causa": "demora del servidor por cola saturada",
        "otro": "envío pausado por mantenimiento",
    }
    links = {"failure": "cause", "fallo": "causa"}
    cases = [
        ("mail delivery failed", "relay timeout", {"failure", "cause"}),
        ("envío fallido", "demora servidor", {"fallo", "causa"}),
        ("mail delivery cancelled", "relay timeout", set()),
        ("envío cancelado", "demora servidor", set()),
    ]
    totals: dict[str, dict[str, float]] = {}
    for mode in ("lexical", "rewrite", "cited"):
        counts: Counter[str] = Counter()
        start = perf_counter()
        for query, rewrite, required in cases:
            scores = {
                key: len(set(query.split()) & set(text.split())) for key, text in documents.items()
            }
            root = max(scores, key=scores.__getitem__)
            found = []
            if mode == "lexical":
                found = sorted(scores, key=scores.__getitem__, reverse=True)[:2]
            elif mode == "rewrite":
                second = max(
                    (key for key in documents if key != root),
                    key=lambda k: len(set(rewrite.split()) & set(documents[k].split())),
                )
                found = [root, second]
                counts["extra_reads"] += 1
            elif query in documents[root] and root in links:
                found = [root, links[root]]
                counts["extra_reads"] += 1
            counts["complete"] += int(bool(required) and required <= set(found))
            counts["unsupported"] += int(bool(found) and set(found) != required)
            counts["false_premise_answers"] += int(not required and bool(found))
        totals[mode] = {**counts, "total_ms": round((perf_counter() - start) * 1000, 4)}
    return totals
