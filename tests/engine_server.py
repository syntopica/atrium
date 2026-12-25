"""A real server with chosen settings over records already received."""

import socket
import threading
import time
from dataclasses import replace

import uvicorn
from hosted_memory import in_project, rpc
from server_memory import PROJECT, send

from atrium.server.add_key import add_key
from atrium.server.build_app import build_app
from atrium.server.embed_received import embed_received
from atrium.server.init_server import init_server
from atrium.server.server_settings import ServerSettings
from atrium.server.turn_lock import TurnLock


def filled(data):
    """A server folder holding three invented records of one project, with vectors."""
    settings = ServerSettings("1" * 32, "http://127.0.0.1:1", 1, None, words_only=True)
    init_server(data, settings)
    send(data, [in_project(name, PROJECT) for name in ("alpha", "beta", "gamma")])
    embed_received(data, TurnLock())
    return data


class EngineServer:
    """Serve ``data`` on a free port; ``key`` may read, remember and sync."""

    def __init__(self, data, body_seconds=60.0, **settings):
        self.data = data
        listener = socket.create_server(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        base = ServerSettings("1" * 32, self.url, port, None)
        if not (data / "keys.jsonl").exists():
            init_server(data, base)
        self.key = add_key(data, f"reader-{port}", frozenset({"read", "remember", "sync"}))
        self.app = build_app(data, replace(base, **settings), body_seconds=body_seconds)
        self.port = port
        self.server = uvicorn.Server(
            uvicorn.Config(self.app, log_level="critical", lifespan="on", ws="none")
        )
        self.thread = threading.Thread(target=self.server.run, args=([listener],), daemon=True)
        self.thread.start()
        deadline = time.monotonic() + 10
        while not self.server.started:
            assert time.monotonic() < deadline
            time.sleep(0.005)

    def call(self, tool, **arguments):
        """Return ``(is_error, text, structured)`` of one tool call."""
        result = rpc(self, self.key, "tools/call", {"name": tool, "arguments": arguments})
        text = "".join(part["text"] for part in result["content"])
        return result.get("isError", False), text, result.get("structuredContent")

    def stop(self):
        self.server.should_exit = True
        self.thread.join(10)


def waited(condition):
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.005)
