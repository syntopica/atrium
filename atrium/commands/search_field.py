"""Print one field from a search result without letting it draw terminal output."""

from atrium.review.escaped_text import escaped_text


def search_field(value: str, limit: int = 200) -> str:
    """Keep control codes visible and each result field on its own line."""
    return escaped_text(" ".join(value.split()))[:limit]
