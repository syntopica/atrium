"""Time a single stateless hosted context request, including connection setup."""

import json
import time
from urllib.request import ProxyHandler, Request, build_opener

from atrium.sync.connection import Connection
from atrium.sync.refuse_redirect import RefuseRedirect


def remote_context(connection: Connection, question: str) -> tuple[float, dict]:
    """Keep failures in the latency sample without exposing response content."""
    started = time.monotonic()
    try:
        rpc = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "context",
                "arguments": {"query": question, "limit": 8, "max_chars": 16000},
            },
        }
        request = Request(
            connection.url + "/mcp",
            json.dumps(rpc).encode(),
            headers={
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
                "Authorization": f"Bearer {connection.key}",
            },
        )
        opener = build_opener(ProxyHandler({}), RefuseRedirect())
        with opener.open(request, timeout=30) as response:
            result = json.loads(response.read(4 * 1024 * 1024))["result"]
        answer = result["structuredContent"]
        if result.get("isError") or answer.get("index_status") == "unavailable":
            raise ValueError
        if not isinstance(answer["evidence"], list) or not all(
            isinstance(item, dict) for item in answer["evidence"]
        ):
            raise ValueError
    except Exception:
        answer = {"evidence": [], "error": True}
    return time.monotonic() - started, answer
