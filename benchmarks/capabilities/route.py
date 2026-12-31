"""Use identifier syntax, never a question label, for the routing control."""

import re


def route(query: str, orders: dict[str, list[str]]) -> str:
    """Prefer available lexical matches on identifier-shaped input."""
    if orders["words"] and re.search(r"\b(?:[A-Z]{3,}|\w+[-_./]\w+)\b", query):
        return "words"
    return "dense"
