"""One call of a tool of the memory server."""

from typing import Any

from atrium.sync.connection import Connection
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError


def call_hosted_tool(
    connection: Connection, name: str, arguments: dict[str, Any], timeout: float
) -> Any:
    """Return the structured answer of the tool ``name``.

    Raises:
        SyncError: no usable answer in ``timeout`` seconds, or a refusal.
    """
    params = {"name": name, "arguments": arguments}
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params}
    answer = server_request(connection, "POST", "/mcp", call, timeout)
    try:
        result = answer["result"]
        if result.get("isError"):
            raise SyncError(f"the server refused the {name} request")
        return result["structuredContent"]
    except (KeyError, TypeError, AttributeError):
        raise SyncError(f"the server's {name} answer has another shape") from None
