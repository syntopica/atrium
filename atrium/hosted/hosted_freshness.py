"""Freshness metadata safe to report from either side of hosted retrieval."""


def hosted_freshness() -> dict[str, str | None]:
    """The server records sync acknowledgments, not the age of applied sources."""
    return {"status": "hosted", "last_refresh": None, "source": None, "source_age_seconds": None}
