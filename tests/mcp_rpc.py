"""One JSON-RPC call to `/mcp`."""

from bearer_header import bearer_header as _auth


def mcp_rpc(client, key, method, params, headers=None):
    return client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        headers={
            "Accept": "application/json, text/event-stream",
            **_auth(key),
            **(headers or {}),
        },
    )
