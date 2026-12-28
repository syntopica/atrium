"""Context requests that require local retrieval even on a hosted client."""


def hosted_context_limit(lane: str, limit: int, max_chars: int) -> str | None:
    """Name the first unsupported option without touching the server."""
    if lane == "substring":
        return "hosted_lane_unsupported"
    if limit > 20:  # noqa: PLR2004 -- the hosted tool's result limit
        return "hosted_limit_exceeded"
    if max_chars > 40000:  # noqa: PLR2004 -- the hosted tool's excerpt budget
        return "hosted_max_chars_exceeded"
    return None
