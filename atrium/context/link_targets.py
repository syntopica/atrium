"""Expose link paths without positions to ordinary retrieval."""

from atrium.context.link_occurrences import link_occurrences


def link_targets(
    text: str, origin: str, *, warnings: set[str] | None = None
) -> list[tuple[str, ...]]:
    """Keep the original candidate order and unsafe-link markers."""
    return [paths for _, _, paths in link_occurrences(text, origin, warnings=warnings)]
