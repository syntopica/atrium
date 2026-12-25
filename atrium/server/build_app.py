"""The server as one ASGI application."""

from pathlib import Path
from urllib.parse import urlsplit

from mcp.server.transport_security import (
    DEFAULT_MAX_REQUEST_BODY_SIZE,
    RequestBodyLimitMiddleware,
    TransportSecuritySettings,
)
from starlette.applications import Starlette
from starlette.routing import Route

from atrium.server.host_guard import HostGuard
from atrium.server.key_gate import KeyGate
from atrium.server.server_settings import ServerSettings
from atrium.server.sync_state_route import sync_state_route
from atrium.server.tools.hosted_app import hosted_app


def build_app(data: Path, settings: ServerSettings) -> Starlette:
    """Return the application that serves the folder ``data``."""
    url = urlsplit(settings.url)
    port = 443 if url.scheme == "https" else 80
    bare = url.netloc.lower().removesuffix(f":{port}")
    # A port left in ``bare`` is not the default one, so it stays required.
    hosts = [bare] if url.port not in (None, port) else [bare, f"{bare}:{port}"]
    security = TransportSecuritySettings(
        allowed_hosts=hosts, allowed_origins=[f"{url.scheme}://{host}" for host in hosts]
    )
    app = hosted_app(data).streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=security,
    )
    app.router.routes.append(sync_state_route(settings.server_id))
    for route in app.routes:
        # Without sessions a GET would hold a stream open that never says anything.
        if isinstance(route, Route) and route.path == "/mcp":
            route.methods = {"POST"}
    # Each one added wraps the ones before it: the key check ends up outermost.
    app.add_middleware(RequestBodyLimitMiddleware, max_body_size=DEFAULT_MAX_REQUEST_BODY_SIZE)
    app.add_middleware(HostGuard, security=security)
    app.add_middleware(KeyGate, data=data, settings=settings)
    return app
