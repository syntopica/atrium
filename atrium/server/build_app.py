"""The server as one ASGI application."""

from functools import partial
from pathlib import Path
from urllib.parse import urlsplit

from mcp.server.transport_security import (
    DEFAULT_MAX_REQUEST_BODY_SIZE,
    RequestBodyLimitMiddleware,
    TransportSecuritySettings,
)
from starlette.applications import Starlette
from starlette.routing import Route

from atrium.server.access_logger import AccessLogger
from atrium.server.background_runs import BackgroundRuns
from atrium.server.body_deadline import BodyDeadline
from atrium.server.engine import Engine
from atrium.server.host_guard import HostGuard
from atrium.server.key_gate import KeyGate
from atrium.server.maintain import maintain
from atrium.server.receipts import Receipts
from atrium.server.request_limit import RequestLimit
from atrium.server.server_settings import ServerSettings
from atrium.server.sync_routes import sync_routes
from atrium.server.tools.hosted_app import hosted_app


def build_app(data: Path, settings: ServerSettings, body_seconds: float = 60.0) -> Starlette:
    """Return the application that serves the folder ``data``."""
    url = urlsplit(settings.url)
    port = 443 if url.scheme == "https" else 80
    bare = url.netloc.lower().removesuffix(f":{port}")
    # A port left in ``bare`` is not the default one, so it stays required.
    hosts = [bare] if url.port not in (None, port) else [bare, f"{bare}:{port}"]
    security = TransportSecuritySettings(
        allowed_hosts=hosts, allowed_origins=[f"{url.scheme}://{host}" for host in hosts]
    )
    engine = Engine(data, settings)
    app = hosted_app(data, engine).streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=security,
    )
    app.state.engine = engine
    job = partial(maintain, data, engine.lock, settings.words_only)

    def maintained() -> None:
        job()
        # A record removed or added must not wait for the next look at the index.
        engine.refresh()

    background = BackgroundRuns(maintained)
    # A start finishes what a crash or a stop interrupted.
    background.kick()
    receipts = Receipts(data)
    app.router.routes.extend(sync_routes(data, settings, background.kick, receipts))
    for route in app.routes:
        # Without sessions a GET would hold a stream open that never says anything.
        if isinstance(route, Route) and route.path == "/mcp":
            route.methods = {"POST"}
    # Each one added wraps the ones before it: the key check ends up outermost.
    app.add_middleware(RequestBodyLimitMiddleware, max_body_size=DEFAULT_MAX_REQUEST_BODY_SIZE)
    app.add_middleware(HostGuard, security=security)
    app.add_middleware(BodyDeadline, seconds=body_seconds)
    app.add_middleware(RequestLimit, maximum=settings.max_requests)
    app.add_middleware(KeyGate, data=data, settings=settings, receipts=receipts)
    app.add_middleware(AccessLogger, data=data, routes=app.routes)
    return app
