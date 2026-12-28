"""A hosted session calling the memory server, for the hosted memory tests."""

import json
from urllib.request import Request, urlopen

from server_memory import PROJECT, exported

from atrium.server.add_key import add_key

MEMORY = {"project": "demo", "title": "Kettle shelf", "summary": "The kettle lives on the shelf."}


def session_key(server, name="hosted", permissions=("remember",)):
    return add_key(server.data, name, frozenset(permissions))


def rpc(server, key, method, params):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    headers = {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
        "Authorization": f"Bearer {key}",
    }
    request = Request(f"{server.url}/mcp", json.dumps(body).encode(), headers)
    with urlopen(request, timeout=120) as response:
        return json.load(response)["result"]


def call_remember(server, key, **arguments):
    """Return ``(is_error, text, structured)`` of one ``remember`` call."""
    result = rpc(server, key, "tools/call", {"name": "remember", "arguments": arguments})
    text = "".join(part["text"] for part in result["content"])
    return result.get("isError", False), text, result.get("structuredContent")


def remembered(server, key, **arguments):
    """Save ``MEMORY`` with ``arguments`` over it and return the receipt."""
    failed, text, receipt = call_remember(server, key, **{**MEMORY, **arguments})
    assert not failed, text
    return receipt


def in_project(name, project):
    """An archived record whose workspace the computer's own index keeps."""
    record = exported(name, project=project)
    record.record["workspace"] = project
    return record


def seeded(computer, server):
    """Give the server one project, sent by ``computer``."""
    computer.records(in_project("seed", PROJECT))
    computer.connect(server)
    computer.sync()
