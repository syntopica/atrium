"""How long a computer waits for the memory server's context answer."""


def hosted_wait_s(lane: str) -> float:
    """Return the seconds; the server ends its rerank in time for them.

    The prompt hooks ask the dense lane and wait 10 s in all, local fallback included.
    """
    return 5.0 if lane == "dense" else 20.0
