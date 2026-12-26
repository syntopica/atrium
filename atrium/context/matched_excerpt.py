"""Produce bounded excerpts centered on the query's actual evidence."""

from atrium.context.focused_excerpt import focused_excerpt


def matched_excerpt(text: str, query: str, budget: int) -> tuple[str, int, int]:
    """Return the excerpt and its original offsets."""
    excerpt, start, end, _ = focused_excerpt(text, query, budget)
    return excerpt, start, end
