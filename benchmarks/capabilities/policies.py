"""One independent manipulation per retrieval arm."""

from collections.abc import Iterator
from time import perf_counter
from typing import Any

from benchmarks.capabilities.alias_order import alias_order
from benchmarks.capabilities.grouped import grouped
from benchmarks.capabilities.route import route


def policies(
    query: str,
    orders: dict[str, list[str]],
    times: dict[str, float],
    documents: dict[str, dict[str, Any]],
) -> Iterator[tuple[str, list[str], float]]:
    """Charge each arm for its underlying retrieval plus selection."""
    for name in ("words", "dense", "fused", "cap", "refill", "alias", "route"):
        start = perf_counter()
        base: str = name if name in orders else "fused"
        if name == "route":
            base = route(query, orders)
        keys = orders[base][:8]
        if name in ("cap", "refill"):
            keys = grouped(orders[base], documents, refill=name == "refill")
        if name == "alias":
            keys = alias_order(query, orders[base], documents)[:8]
        elapsed = times[base] + (perf_counter() - start) * 1000
        if name == "route" and base == "dense":
            elapsed += times["words"]
        yield name, keys, elapsed
