"""Contrast a literal identifier with terms shared by multiple projects."""

import re
from typing import Any


def alias_order(query: str, order: list[str], documents: dict[str, dict[str, Any]]) -> list[str]:
    """Move a hit up one position for a term confined to one project."""
    terms = set(re.findall(r"\w{4,}", query.casefold()))
    matches = {
        k: terms.intersection(re.findall(r"\w+", documents[k]["text"].casefold())) for k in order
    }
    unique = {
        t for t in terms if len({documents[k]["project"] for k in order if t in matches[k]}) == 1
    }
    boosted = list(order)
    for i in range(1, len(boosted)):
        if matches[boosted[i]] & unique and not matches[boosted[i - 1]] & unique:
            boosted[i - 1], boosted[i] = boosted[i], boosted[i - 1]
    return boosted
