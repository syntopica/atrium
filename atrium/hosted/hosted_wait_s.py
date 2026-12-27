"""How long the memory server has to give a context answer."""


def hosted_wait_s(lane: str) -> float:
    """Return the seconds; the server ends its rerank in time, the client waits 1 s more.

    The prompt hooks ask the dense lane and have 10 s in all, local fallback included.
    """
    return 5.0 if lane == "dense" else 20.0
