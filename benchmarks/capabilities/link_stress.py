"""Seven-turn session with answers reachable only through one of seven links."""

from typing import Any

from tokenizers import Tokenizer

from benchmarks.capabilities.expansion import expansion


def link_stress(tokenizer: Tokenizer) -> dict[str, dict[str, int]]:
    """Rotate the requested target and put it first in the secondary ranking."""
    roots = [f"root{i}" for i in range(5)]
    targets = [f"zone{i}" for i in range(7)]
    documents: dict[str, dict[str, Any]] = {
        k: {"text": f"Routing index {k}", "links": []} for k in roots
    }
    documents[roots[0]]["links"] = targets
    for i, k in enumerate(targets):
        documents[k] = {
            "text": f"Zone {i} delivery instructions. Verify the signed receipt before confirming that the parcel arrived. Destination bay {i + 10}.",
            "links": [],
        }
    report = {}
    for mode in ("roots", "eager", "menu", "pull"):
        found = reads = tokens = failed = 0
        for key in targets:
            ranking = [*roots, key, *(k for k in targets if k != key)]
            keys, hint, extra = expansion(mode, ranking, documents)
            found += int(key in keys)
            failed += int(bool(extra) and key not in keys)
            reads += extra
            text = (hint + "\n" if hint else "") + "\n".join(documents[k]["text"] for k in keys)
            tokens += len(tokenizer.encode(text, add_special_tokens=False).ids)
        report[mode] = {"found": found, "reads": reads, "unhelpful_reads": failed, "tokens": tokens}
    return report
