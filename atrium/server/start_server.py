"""Serve a server folder until the process is told to stop."""

import os
import signal
import socket
import sys
from pathlib import Path

import uvicorn

from atrium.server.bind_socket import bind_socket
from atrium.server.lock_socket import lock_socket
from atrium.server.server_settings import ServerSettings


def start_server(data: Path) -> int:
    """Listen where the settings of ``data`` say and answer until stopped."""
    settings = ServerSettings.read(data)
    # The engine reads the folder's ledgers and its thread count from these.
    os.environ["ATRIUM_STATE"] = str(data)
    os.environ["ATRIUM_THREADS"] = str(settings.threads)
    from atrium.server.build_app import build_app

    app = build_app(data, settings)
    if settings.socket is None:
        listener = socket.create_server(("127.0.0.1", settings.port or 0))
    else:
        lock_socket(Path(settings.socket))
        listener = bind_socket(Path(settings.socket))
    # uvicorn raises the signal again once it has drained; exit through `finally`.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    config = uvicorn.Config(
        app,
        access_log=False,
        log_level="warning",
        server_header=False,
        ws="none",
        lifespan="on",
        # A stalled upload must not keep a stopped server alive.
        timeout_graceful_shutdown=10,
    )
    try:
        uvicorn.Server(config).run(sockets=[listener])
    except KeyboardInterrupt:
        pass
    finally:
        listener.close()
        if settings.socket is not None:
            Path(settings.socket).unlink(missing_ok=True)
    return 0
