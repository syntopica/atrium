"""Bound the excerpt while preserving the match point for smaller previews."""

from atrium.context.excerpt_match import excerpt_match


def focused_excerpt(text: str, query: str, budget: int) -> tuple[str, int, int, int]:
    """Return original offsets and a focus measured in characters of the excerpt."""
    if len(text) <= min(budget, 220):
        return text, 0, len(text), 0
    match = excerpt_match(text, query)
    focus = 0
    if match is not None:
        left, right = match
        focus = left + min(right - left, budget) // 2
    start = max(0, min(focus - budget // 2, len(text) - budget))
    end = min(start + budget, len(text))
    return text[start:end], start, end, focus - start
