"""Score complete evidence, failures and the cost of each rendered turn."""

from collections.abc import Iterator
from time import perf_counter
from typing import Any

from tokenizers import Tokenizer

from benchmarks.capabilities.expansion import expansion
from benchmarks.capabilities.policies import policies


def measure(
    case: dict[str, Any],
    orders: dict[str, list[str]],
    times: dict[str, float],
    documents: dict[str, dict[str, Any]],
    tokenizer: Tokenizer,
) -> Iterator[tuple[str, dict[str, float]]]:
    """Keep relevance judgments out of every policy decision."""
    deadline_ms = 3000
    needed = set(case["required"])
    baseline = needed.issubset(orders["fused"][:8])
    for name, keys, ms in policies(case["query"], orders, times, documents):
        complete = bool(needed) and needed.issubset(keys)
        yield (
            name,
            {
                "complete": int(complete),
                "lost": int(bool(needed) and baseline and not complete),
                "multiple": int(complete and len(needed) > 1),
                "negative_returned": int(not needed and bool(keys)),
                "over_3000ms": int(ms > deadline_ms),
                "ms": ms,
            },
        )
    for mode in ("roots", "eager", "menu", "pull"):
        start = perf_counter()
        keys, hint, reads = expansion(mode, orders["fused"], documents)
        tokens = len(
            tokenizer.encode(
                (hint + "\n" if hint else "") + "\n".join(documents[k]["text"] for k in keys),
                add_special_tokens=False,
            ).ids
        )
        elapsed = times["fused"] + (perf_counter() - start) * 1000
        yield (
            mode,
            {
                "complete": int(bool(needed) and needed.issubset(keys)),
                "linked_complete": int(case["category"] == "linked" and needed.issubset(keys)),
                "useful": len(needed.intersection(keys)),
                "tokens": tokens,
                "reads": reads,
                "unhelpful_reads": int(bool(reads) and keys[-1] not in needed),
                "ms": elapsed,
            },
        )
