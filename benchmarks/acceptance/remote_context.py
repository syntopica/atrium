"""Time a single stateless hosted context request, including connection setup."""

import time

from atrium.hosted.call_hosted_tool import call_hosted_tool
from atrium.sync.connection import Connection


def remote_context(connection: Connection, question: str) -> tuple[float, dict]:
    """Keep failures in the latency sample without exposing response content."""
    started = time.monotonic()
    try:
        arguments = {"query": question, "limit": 8, "max_chars": 16000}
        answer = call_hosted_tool(connection, "context", arguments, 30.0)
        if answer.get("index_status") == "unavailable" or not all(
            isinstance(item, dict) for item in answer["evidence"]
        ):
            raise ValueError
    except Exception:
        answer = {"evidence": [], "error": True}
    return time.monotonic() - started, answer
